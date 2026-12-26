`timescale 1ns/1ps
module tb_six;
    reg clk = 0, rst = 1;
    always #5 clk = ~clk;
    riscv dut(.clk(clk), .rst(rst));
    integer i, fd, cycle, last_write = 0, writes = 0, stores = 0;
    integer branches = 0, misses = 0;
    initial begin
        fd = $fopen("build/six.hex", "w");
        if (!fd) $fatal(1, "Cannot open write trace");
        for (i = 0; i < 1024; i = i + 1) begin
            dut.U_IM.memory[i] = 32'h00000013;
            dut.U_DM.memory[i] = 0;
        end
        $readmemh("sim/test_program.hex", dut.U_IM.memory, 0, 36);
        dut.U_IM.memory[37] = 32'h0000006f;
        repeat (3) @(negedge clk);
        #1 rst = 0;
        for (cycle = 1; cycle <= 700; cycle = cycle + 1) begin
            @(negedge clk);
            if (dut.RFWrite_WB && dut.WR_WB != 0) begin
                if ($isunknown(dut.WD)) $fatal(1, "Unknown write at %d", cycle);
                $fdisplay(fd, "%010h", {dut.WR_WB, dut.WD});
                writes = writes + 1;
                last_write = cycle;
            end
            if (dut.DMCtrl_MEM) stores = stores + 1;
            if (dut.U_ControlUnit.is_beq || dut.U_ControlUnit.is_bne) begin
                branches = branches + 1;
                if (dut.U_ControlUnit.branch_mispredict_EX) misses = misses + 1;
            end
        end
        $fclose(fd);
        if (dut.U_RF.register[2] !== 192 || dut.U_RF.register[3] !== 192 ||
            dut.U_RF.register[5] !== 192 || dut.U_RF.register[28] !== 171 ||
            dut.U_DM.memory[20] !== 171 || stores != 4 || writes != 382 ||
            branches != 181 || misses != 3 || last_write != 577)
            $fatal(1, "Competition program mismatch");
        $display("PASS six writes=%0d last_write=%0d stores=%0d branches=%0d misses=%0d",
                 writes, last_write, stores, branches, misses);
        $finish;
    end
endmodule
