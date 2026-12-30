`timescale 1ns/1ps
module tb_seven;
    reg clk = 0, rst = 1;
    riscv board(.clk(clk), .rst(rst));
    wire [9:0] dm_addr = board.dm_addr;
    wire im_read = board.im_read, dm_read = board.dm_read, dm_write = board.dm_write;
    wire retire_valid = board.retire_valid, fault = board.fault;
    wire [31:0] dm_wdata = board.dm_wdata, retire_pc = board.retire_pc;
    wire [31:0] retire_data = board.retire_data;
    wire [4:0] retire_rd = board.retire_rd;
    wire [3:0] dm_wstrb = board.dm_wstrb, fault_cause = board.fault_cause;
    always #6.25 clk = ~clk;

    reg [31:0] expected_dm [0:1023];
    wire [31:0] mask = {{8{dm_wstrb[3]}}, {8{dm_wstrb[2]}}, {8{dm_wstrb[1]}}, {8{dm_wstrb[0]}}};
    wire [46:0] request = {dm_write, dm_wstrb, dm_addr,
                           (dm_write ? dm_wdata & mask : board.U_DM.memory[dm_addr])};
    reg [68:0] trace [0:4095];
    reg [46:0] bus [0:4095];
    reg [3:0] expected_cause;
    integer count, accesses, stop_pc, i, fd;
    integer cycle = 0, commits = 0, transactions = 0, writes = 0, last_write = 0, last_commit = 0;
    integer branches = 0, misses = 0, stalls = 0, redirects = 0;
    string name, folder;
    reg checking = 0;

    always @(posedge clk) begin
        if (rst && {dm_read,dm_write,retire_valid,im_read,dm_wstrb} !== 8'b0)
            $fatal(1, "Side effect during reset");
        if (checking && !rst) begin
            if ((^{im_read,dm_read,dm_write,dm_wstrb,retire_valid,fault}) === 1'bx)
                $fatal(1, "Unknown control signal at cycle %0d", cycle);
            if (dm_write && dm_read) $fatal(1, "Conflicting data requests");
            if (dm_write != (|dm_wstrb)) $fatal(1, "Invalid byte enables");
            if (dm_write || dm_read) begin
                if (transactions >= accesses || request !== bus[transactions])
                    $fatal(1, "Bus[%0d] expected=%h got=%h", transactions, bus[transactions], request);
                transactions = transactions + 1;
            end
        end
    end

    initial begin
        if (!$value$plusargs("NAME=%s", name) || !$value$plusargs("COUNT=%d", count) ||
            !$value$plusargs("ACCESSES=%d", accesses) || !$value$plusargs("STOP=%d", stop_pc) ||
            !$value$plusargs("CAUSE=%d", expected_cause))
            $fatal(1, "Missing test parameters");
        folder = {"build/", name, "/"};
        $readmemh({folder, "im.hex"}, board.U_IM.memory);
        $readmemh({folder, "trace.hex"}, trace, 0, count - 1);
        if (accesses > 0) $readmemh({folder, "bus.hex"}, bus, 0, accesses - 1);
        $readmemh({folder, "dm.hex"}, expected_dm);
        for (i = 0; i < 1024; i = i + 1) board.U_DM.memory[i] = 0;
        if (name == "contest") begin
            fd = $fopen("build/seven.hex", "w");
            if (!fd) $fatal(1, "Cannot open write trace");
        end
        if ($test$plusargs("VCD")) begin
            $dumpfile("build/contest.vcd");
            $dumpvars(0, board.U_Core);
        end
        repeat (3) @(negedge clk);
        if (name == "bypass") begin
            // Cancel the first store before its sampling edge, then start afresh.
            rst = 0;
            repeat (7) @(negedge clk);
            if (dm_write !== 1) $fatal(1, "Expected pending SW");
            rst = 1;
            repeat (2) @(negedge clk);
            if (board.U_DM.memory[3] !== 0) $fatal(1, "Canceled store wrote memory");
        end
        checking = 1;
        #1 rst = 0;
        while (!fault && cycle < 5 * count + 40) begin
            @(negedge clk);
            cycle = cycle + 1;
`ifndef NETLIST
            if (board.U_Core.stall) stalls = stalls + 1;
            if (board.U_Core.redirect) redirects = redirects + 1;
            if (board.U_Core.control && board.U_Core.x_branch) begin
                branches = branches + 1;
                if (board.U_Core.redirect) misses = misses + 1;
            end
`endif
            if (retire_valid) begin
                if (commits >= count || {retire_pc,retire_rd,retire_data} !== trace[commits])
                    $fatal(1, "%s commit[%0d] expected=%h got=%h", name, commits,
                           trace[commits], {retire_pc,retire_rd,retire_data});
                commits = commits + 1;
                last_commit = cycle;
                if (retire_rd != 0) begin
                    if (name == "contest") $fdisplay(fd, "%010h", {retire_rd, retire_data});
                    writes = writes + 1;
                    last_write = cycle;
                end
            end
        end
        if ({fault,retire_valid,im_read,dm_read,dm_write} !== 5'b10000 ||
            fault_cause !== expected_cause || retire_pc !== stop_pc ||
            commits != count || transactions != accesses)
            $fatal(1, "%s stop PC=%h cause=%d expected=%d commits=%0d bus=%0d",
                   name, retire_pc, fault_cause, expected_cause, commits, transactions);
        repeat (4) begin
            @(negedge clk);
            if ({fault,retire_valid,im_read,dm_read,dm_write} !== 5'b10000 ||
                fault_cause !== expected_cause || retire_pc !== stop_pc)
                $fatal(1, "Fault was not held");
        end
        for (i = 0; i < 1024; i = i + 1)
            if (board.U_DM.memory[i] !== expected_dm[i]) $fatal(1, "%s DM[%0d] mismatch", name, i);
        if (name == "contest") begin
            $fclose(fd);
            if (last_write != 581 || last_commit != 583 || writes != 382)
                $fatal(1, "Unexpected timing or write count");
`ifndef NETLIST
            if (branches != 181 || misses != 3 || stalls != 1 || redirects != 4)
                $fatal(1, "Control counters differ from the contest trace");
            $display("CONTROL branches=%0d misses=%0d stalls=%0d redirects=%0d",
                     branches, misses, stalls, redirects);
`endif
        end
`ifndef NETLIST
        if ((name == "immediate" || name == "upper" || name == "copy") && stalls != 0)
            $fatal(1, "Unnecessary load stall");
        if (name == "base" && stalls != 2) $fatal(1, "Store address hazards");
`endif
        if (name == "copy" && last_commit != count + 5) $fatal(1, "Store data stall");
        if (name == "short" && last_commit != count + 5 + 1 + 2 + 3)
            $fatal(1, "Unexpected short jump timing");
        $display("PASS seven %s commits=%0d requests=%0d writes=%0d last_write=%0d last_commit=%0d cause=%0d",
                 name, commits, transactions, writes, last_write, last_commit, fault_cause);
        $finish;
    end
endmodule
