module execute7 (
    input wire [31:0] a, b, imm, seq_pc, direct_target,
    input wire [2:0] f3,
    input wire alt, use_imm, load, store, branch, jal, jalr, lui, auipc,
    output wire [31:0] result, target,
    output wire taken, misaligned
);
    wire [31:0] operand = use_imm ? imm : b;
    wire [31:0] addr = a + imm;
    wire [31:0] indirect = {addr[31:1], 1'b0};
    // One comparator serves SLT[U], SLTI[U] and all four ordered branches.
    wire less_u = a < operand;
    wire less_s = less_u ^ a[31] ^ operand[31];
    wire predicate = f3[2] ? (f3[1] ? less_u : less_s) : a == b;
    wire bad_data = (f3[0] && addr[0]) || (f3[1] && |addr[1:0]);
    assign target = jalr ? indirect : direct_target;
    assign taken = jal || jalr || (branch && (predicate ^ f3[0]));
    assign misaligned = ((load || store) && bad_data) || (taken && target[1]);

    reg [31:0] alu;
    always @* begin
        case (f3)
            3'b000: alu = use_imm ? addr : (alt ? a - b : a + b);
            3'b001: alu = a << operand[4:0];
            3'b010: alu = {31'b0, less_s};
            3'b011: alu = {31'b0, less_u};
            3'b100: alu = a ^ operand;
            3'b101: begin
                if (alt) alu = $signed(a) >>> operand[4:0];
                else     alu = a >> operand[4:0];
            end
            3'b110: alu = a | operand;
            3'b111: alu = a & operand;
        endcase
    end
    // AUIPC shares the PC-relative adder with JAL and conditional branches.
    assign result = (jal || jalr) ? seq_pc : (load || store) ? addr :
                    lui ? imm : auipc ? direct_target : alu;
endmodule
