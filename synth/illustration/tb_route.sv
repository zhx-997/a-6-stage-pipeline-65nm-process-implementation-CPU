`timescale 1ns/1ps
// Connect the two competition memories to the routed demonstration core.
module tb_route;
    reg clk = 0, rst = 1;
    always #5 clk = ~clk;
    wire [9:0] im_addr, dm_addr;
    wire [31:0] ins, dm_data, store_data, data;
    wire im_read, store, wb_en;
    wire [4:0] rd;
    riscv6_view dut(
        .clk(clk), .rst(rst),
        .U_IM_addr(im_addr), .U_IM_InsMemRW(im_read), .U_IM_Ins(ins),
        .U_DM_Addr(dm_addr), .U_DM_DMCtrl(store), .U_DM_WD(store_data), .U_DM_RD(dm_data),
        .RFWrite_WB(wb_en), .WR_WB(rd), .WD(data)
    );
    IM im(.clk(clk), .addr(im_addr), .InsMemRW(im_read), .Ins(ins));
    DM dm(.clk(clk), .Addr(dm_addr), .WD(store_data), .DMCtrl(store), .RD(dm_data));
    integer i, cycle, writes=0, stores=0, last_write=0;
    reg [39:0] expected [0:381];
    initial begin
        for (i=0; i<1024; i=i+1) begin
            im.memory[i] = 32'h00000013;
            dm.memory[i] = 0;
        end
        $readmemh("sim/test_program.hex", im.memory, 0, 36);
        im.memory[37] = 32'h0000006f;
        $readmemh("build/gold.hex", expected);
        $dumpfile("build/six-view/route.vcd");
        $dumpvars(1, dut);
        repeat (3) @(negedge clk);
        #1 rst = 0;
        for (cycle=1; cycle<=700; cycle=cycle+1) begin
            @(negedge clk);
            if ((^{wb_en,store}) === 1'bx) $fatal(1,"Invalid write enable at cycle %0d",cycle);
            if (wb_en && (^rd) === 1'bx) $fatal(1,"Unknown destination at cycle %0d",cycle);
            if (wb_en && rd!=0) begin
                if (writes>=382 || {3'b000,rd,data}!==expected[writes])
                    $fatal(1,"Register write %0d differs at cycle %0d",writes,cycle);
                writes=writes+1;
                last_write=cycle;
            end
            if (store) begin
                case (stores)
                    0: if ({dm_addr,store_data}!=={10'd1,32'd4}) $fatal(1,"SW 0");
                    1: if ({dm_addr,store_data}!=={10'd0,32'd12}) $fatal(1,"SW 1");
                    2: if ({dm_addr,store_data}!=={10'd1,32'd0}) $fatal(1,"SW 2");
                    3: if ({dm_addr,store_data}!=={10'd20,32'd171}) $fatal(1,"SW 3");
                    default: $fatal(1,"Unexpected SW");
                endcase
                stores=stores+1;
            end
        end
        if (writes!=382 || last_write!=577 || stores!=4 || dm.memory[20]!==171)
            $fatal(1,"Wrong contest result");
        $display("PASS six-view writes=%0d stores=%0d last_write=%0d",writes,stores,last_write);
        $finish;
    end
endmodule
