// Contest harness. The ASIC boundary is riscv7 in seven/rtl.
module riscv(input wire clk, rst);
    wire [9:0] im_addr, dm_addr;
    wire im_read, dm_read, dm_write, retire_valid, fault;
    wire [31:0] im_data, dm_rdata, dm_wdata, retire_pc, retire_data;
    wire [4:0] retire_rd;
    wire [3:0] dm_wstrb, fault_cause;

    riscv7 U_Core(.*);
    IM7 U_IM(.clk(clk), .en(im_read), .addr(im_addr), .data(im_data));
    DM7 U_DM(.clk(clk), .rd(dm_read), .wr(dm_write), .addr(dm_addr),
             .wstrb(dm_wstrb), .wdata(dm_wdata), .rdata(dm_rdata));
endmodule

module IM7(input wire clk, en, input wire [9:0] addr, output reg [31:0] data);
    reg [31:0] memory [0:1023];
    always @(posedge clk)
        if (en) data <= memory[addr];
endmodule

module DM7(input wire clk, rd, wr, input wire [9:0] addr,
           input wire [3:0] wstrb,
           input wire [31:0] wdata, output reg [31:0] rdata);
    reg [31:0] memory [0:1023];
    integer lane;
    always @(posedge clk) begin
        for (lane = 0; lane < 4; lane = lane + 1)
            if (wr && wstrb[lane]) memory[addr][8*lane +: 8] <= wdata[8*lane +: 8];
        if (rd) rdata <= memory[addr];
    end
endmodule
