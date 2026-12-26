// SAT miter for the combinational decode/execute boundary. All input bits
// are free. The word index fixes only the two alignment bits of the PC.
module isa_contract(
    input wire [31:0] insn, a, b,
    input wire [29:0] pc_word,
    output wire mismatch
);
    wire [31:0] pc = {pc_word, 2'b00};
    wire [31:0] imm, result, target;
    wire [4:0] rd;
    wire use_a, use_b, use_imm, load, store, branch, jal, jalr, legal;
    wire taken, misaligned;
    decode7 decode(.*);
    execute7 execute(.seq_pc(pc + 4), .direct_target(pc + imm), .f3(insn[14:12]),
                     .alt(insn[30]), .*);

    // Match whole instruction masks independently of the RTL decision tree.
    wire [31:0] r = insn & 32'hfe00707f;
    wire [31:0] i = insn & 32'h0000707f;
    wire [31:0] si = $signed(insn) >>> 20;
    wire [31:0] ss = (si & 32'hffffffe0) | {27'd0, insn[11:7]};
    wire [31:0] sb = {{20{insn[31]}}, insn[7], insn[30:25], insn[11:8], 1'b0};
    wire [31:0] sj = {{12{insn[31]}}, insn[19:12], insn[20], insn[30:21], 1'b0};
    wire is_lw = i == 32'h2003, is_sw = i == 32'h2023;
    wire is_beq = i == 32'h0063, is_bne = i == 32'h1063;
    wire is_jal = insn[6:0] == 7'h6f, is_jalr = i == 32'h0067;
    wire is_b = is_beq || is_bne;
    wire redirect = is_jal || is_jalr || (is_beq && a == b) || (is_bne && a != b);
    wire [31:0] jump = is_jalr ? (a + si) & 32'hfffffffe : pc + (is_jal ? sj : sb);
    reg [31:0] value;
    reg supported;
    always @* begin
        supported = 1;
        case (r)
            32'h00000033: value = a + b;
            32'h40000033: value = a - b;
            32'h00001033: value = a << b[4:0];
            32'h00004033: value = a ^ b;
            32'h00005033: value = a >> b[4:0];
            32'h40005033: value = $signed(a) >>> b[4:0];
            32'h00006033: value = a | b;
            32'h00007033: value = a & b;
            32'h00001013: value = a << insn[24:20];
            32'h00005013: value = a >> insn[24:20];
            32'h40005013: value = $signed(a) >>> insn[24:20];
            default: begin
                case (i)
                    32'h0013: value = a + si;
                    32'h4013: value = a ^ si;
                    32'h6013: value = a | si;
                    32'h2003: value = a + si;
                    32'h2023: value = a + ss;
                    default: begin
                        supported = is_b || is_jal || is_jalr;
                        value = pc + 4;
                    end
                endcase
            end
        endcase
    end
    wire align_error = ((is_lw || is_sw) && |value[1:0]) || (redirect && |jump[1:0]);
    wire [4:0] dest = is_sw || is_b ? 0 : insn[11:7];
    wire rs2_needed = is_b || is_sw || insn[6:0] == 7'h33;
    assign mismatch = legal != supported || (supported && (
        {load, store, branch, jal, jalr} != {is_lw, is_sw, is_b, is_jal, is_jalr} ||
        rd != dest || use_a != !is_jal || use_b != rs2_needed ||
        (!is_b && result != value) || misaligned != align_error || taken != redirect ||
        (redirect && target != jump)));
endmodule
