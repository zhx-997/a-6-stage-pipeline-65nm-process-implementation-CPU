// Contest harness. The ASIC boundary is riscv7 in seven/rtl.
module riscv(input wire clk, rst);
    wire [9:0] im_addr, dm_addr;
    wire im_read, dm_read, dm_write, retire_valid, fault;
    wire [31:0] im_data, dm_rdata, dm_wdata, retire_pc, retire_data;
    wire [4:0] retire_rd;

    riscv7 U_Core(.*);
    IM7 U_IM(.clk(clk), .en(im_read), .addr(im_addr), .data(im_data));
    DM7 U_DM(.clk(clk), .rd(dm_read), .wr(dm_write), .addr(dm_addr),
             .wdata(dm_wdata), .rdata(dm_rdata));
endmodule

module IM7(input wire clk, en, input wire [9:0] addr, output reg [31:0] data);
    reg [31:0] memory [0:1023];
    always @(posedge clk)
        if (en) data <= memory[addr];
endmodule

module DM7(input wire clk, rd, wr, input wire [9:0] addr,
           input wire [31:0] wdata, output reg [31:0] rdata);
    reg [31:0] memory [0:1023];
    always @(posedge clk) begin
        if (wr) memory[addr] <= wdata;
        if (rd) rdata <= memory[addr];
    end
endmodule
