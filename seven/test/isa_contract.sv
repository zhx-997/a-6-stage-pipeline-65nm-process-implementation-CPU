// SAT miter for the combinational decode/execute boundary. All input bits
// are free. The word index fixes only the two alignment bits of the PC.
module isa_contract(
    input wire [31:0] insn, a, b, word,
    input wire [29:0] pc_word,
    output wire mismatch
);
    wire [31:0] pc = {pc_word, 2'b00};
    wire [31:0] imm, result, target;
    wire [4:0] rd;
    wire use_a, use_b, use_imm, load, store, branch, jal, jalr, legal;
    wire lui, auipc, ecall, ebreak, taken, misaligned;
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
    wire [31:0] su = insn & 32'hfffff000;
    wire is_lui = insn[6:0] == 7'h37, is_auipc = insn[6:0] == 7'h17;
    wire is_lb = i == 32'h0003, is_lh = i == 32'h1003, is_lw = i == 32'h2003;
    wire is_lbu = i == 32'h4003, is_lhu = i == 32'h5003;
    wire is_sb = i == 32'h0023, is_sh = i == 32'h1023, is_sw = i == 32'h2023;
    wire is_load = is_lb || is_lh || is_lw || is_lbu || is_lhu;
    wire is_store = is_sb || is_sh || is_sw;
    wire is_fence = i == 32'h000f;
    wire is_ecall = insn == 32'h00000073, is_ebreak = insn == 32'h00100073;
    wire no_operands = is_fence || is_ecall || is_ebreak;
    wire is_beq = i == 32'h0063, is_bne = i == 32'h1063;
    wire is_blt = i == 32'h4063, is_bge = i == 32'h5063;
    wire is_bltu = i == 32'h6063, is_bgeu = i == 32'h7063;
    wire is_jal = insn[6:0] == 7'h6f, is_jalr = i == 32'h0067;
    wire is_b = is_beq || is_bne || is_blt || is_bge || is_bltu || is_bgeu;
    wire redirect = is_jal || is_jalr || (is_beq && a == b) || (is_bne && a != b) ||
                    (is_blt && $signed(a) < $signed(b)) || (is_bge && $signed(a) >= $signed(b)) ||
                    (is_bltu && a < b) || (is_bgeu && a >= b);
    wire [31:0] jump = is_jalr ? (a + si) & 32'hfffffffe : pc + (is_jal ? sj : sb);
    reg [31:0] value;
    reg supported;
    always @* begin
        supported = 1;
        case (r)
            32'h00000033: value = a + b;
            32'h40000033: value = a - b;
            32'h00001033: value = a << b[4:0];
            32'h00002033: value = {31'b0, $signed(a) < $signed(b)};
            32'h00003033: value = {31'b0, a < b};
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
                    32'h2013: value = {31'b0, $signed(a) < $signed(si)};
                    32'h3013: value = {31'b0, a < si};
                    32'h4013: value = a ^ si;
                    32'h6013: value = a | si;
                    32'h7013: value = a & si;
                    32'h0003, 32'h1003, 32'h2003, 32'h4003, 32'h5003: value = a + si;
                    32'h0023, 32'h1023, 32'h2023: value = a + ss;
                    default: begin
                        supported = is_b || is_jal || is_jalr || is_lui || is_auipc || no_operands;
                        value = is_lui ? su : is_auipc ? pc + su : pc + 4;
                    end
                endcase
            end
        endcase
    end
    wire align_error = ((is_lw || is_sw) && |value[1:0]) ||
                       ((is_lh || is_lhu || is_sh) && value[0]) || (redirect && |jump[1:0]);
    wire [4:0] dest = is_store || is_b || no_operands ? 0 : insn[11:7];
    wire rs1_needed = !(is_jal || is_lui || is_auipc || no_operands);
    wire rs2_needed = is_b || is_store || insn[6:0] == 7'h33;

    // Check enabled bytes against the addressed little-endian bit range.
    wire [31:0] extended, wdata;
    wire [3:0] wstrb;
    load7 ld(.word(word), .offset(result[1:0]), .f3(insn[14:12]), .value(extended));
    store7 st(.data(b), .offset(result[1:0]), .size(insn[13:12]),
              .write(legal && store && !misaligned), .wdata(wdata), .wstrb(wstrb));
    wire [4:0] shift = {value[1:0], 3'b0};
    wire [31:0] slice = word >> shift;
    wire [31:0] expected_load = is_lb ? {{24{slice[7]}}, slice[7:0]} :
                                is_lh ? {{16{slice[15]}}, slice[15:0]} :
                                is_lbu ? slice & 255 : is_lhu ? slice & 65535 : word;
    wire [3:0] mask = is_sb ? 4'h1 : is_sh ? 4'h3 : 4'hf;
    wire [31:0] bits = is_sb ? 32'hff : is_sh ? 32'hffff : 32'hffffffff;
    wire [3:0] enables = is_store && !align_error ? mask << value[1:0] : 0;
    assign mismatch = legal != supported || (supported && (
        {load, store, branch, jal, jalr} != {is_load, is_store, is_b, is_jal, is_jalr} ||
        {lui, auipc, ecall, ebreak} != {is_lui, is_auipc, is_ecall, is_ebreak} ||
        rd != dest || use_a != rs1_needed || use_b != rs2_needed ||
        (!is_b && !no_operands && result != value) || misaligned != align_error ||
        taken != redirect || (redirect && target != jump) ||
        (is_load && !align_error && extended != expected_load) ||
        (is_store && !align_error && ((wdata >> shift) & bits) != (b & bits))
    )) || wstrb != enables;
endmodule
