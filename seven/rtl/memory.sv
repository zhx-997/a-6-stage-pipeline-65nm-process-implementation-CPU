// Little-endian SRAM. MEM2 extends the selected lane before any forwarding.
module load7 (
    input wire [31:0] word,
    input wire [1:0] offset,
    input wire [2:0] f3,
    output wire [31:0] value
);
    wire [15:0] halfword = offset[1] ? word[31:16] : word[15:0];
    wire [7:0] octet = offset[0] ? halfword[15:8] : halfword[7:0];
    wire sign_half = !f3[2] && halfword[15];
    wire sign_byte = !f3[2] && octet[7];
    assign value = f3[1] ? word :
                   f3[0] ? {{16{sign_half}}, halfword} : {{24{sign_byte}}, octet};
endmodule

// MEM1 repeats narrow values on each lane. Only enabled bytes change.
module store7 (
    input wire [31:0] data,
    input wire [1:0] offset, size,
    input wire write,
    output wire [31:0] wdata,
    output wire [3:0] wstrb
);
    wire [3:0] lanes = size[1] ? 4'b1111 :
                       size[0] ? (offset[1] ? 4'b1100 : 4'b0011) :
                                 (4'b0001 << offset);
    assign wstrb = write ? lanes : 4'b0000;
    assign wdata = size[1] ? data : size[0] ? {2{data[15:0]}} : {4{data[7:0]}};
endmodule
