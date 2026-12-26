module execute7 (
    input wire [31:0] a, b, imm, seq_pc, direct_target,
    input wire [2:0] f3,
    input wire alt, use_imm, load, store, branch, jal, jalr,
    output wire [31:0] result, target,
    output wire taken, misaligned
);
    wire [31:0] operand = use_imm ? imm : b;
    wire [31:0] addr = a + imm;
    wire [31:0] indirect = {addr[31:1], 1'b0};
    assign target = jalr ? indirect : direct_target;
    assign taken = jal || jalr || (branch && ((a == b) ^ f3[0]));
    assign misaligned = ((load || store) && |addr[1:0]) || (taken && target[1]);

    reg [31:0] alu;
    always @* begin
        case (f3)
            3'b000: alu = use_imm ? addr : (alt ? a - b : a + b);
            3'b001: alu = a << operand[4:0];
            3'b100: alu = a ^ operand;
            3'b101: begin
                if (alt) alu = $signed(a) >>> operand[4:0];
                else     alu = a >> operand[4:0];
            end
            3'b110: alu = a | operand;
            3'b111: alu = a & operand;
            default: alu = 0;
        endcase
    end
    assign result = (jal || jalr) ? seq_pc : (load || store) ? addr : alu;
endmodule
