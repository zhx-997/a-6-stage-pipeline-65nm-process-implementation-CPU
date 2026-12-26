// In-order CPU117 core. Both SRAM interfaces sample on the rising edge.
// Addresses are word indices in separate 1024-word instruction/data banks.
module riscv7 (
    input  wire clk, rst,
    output wire im_read,
    output wire [9:0] im_addr,
    input  wire [31:0] im_data,
    output wire dm_read, dm_write,
    output wire [9:0] dm_addr,
    output wire [31:0] dm_wdata,
    input  wire [31:0] dm_rdata,
    output wire retire_valid,
    output wire [31:0] retire_pc, retire_data,
    output wire [4:0] retire_rd,
    output reg fault
);
    localparam [31:0] RESET_PC = 32'h0000_2000;
    reg [31:0] pc, f_pc, f_pred, d_pc, d_pred, insn;
    reg f_valid, d_valid, x_valid, m_valid, q_valid, w_valid;
    reg stopping, m_fault, q_fault;
    reg [31:0] x_pc, x_pred, x_seq, x_target, x_a, x_b, x_imm;
    reg [2:0] x_f3;
    reg x_alt, x_use_imm, x_load, x_store, x_branch, x_jal, x_jalr, x_legal;
    reg [3:0] sel_a, sel_b;
    reg [4:0] x_rd, m_rd, q_rd, w_rd;
    reg [31:0] m_pc, m_result, m_data, q_pc, q_result, w_pc, w_data;
    reg m_load, m_store, q_load;
    wire [31:0] predicted, imm, rf_a, rf_b, result, target;
    wire [4:0] rd;
    wire [4:0] rs1 = insn[19:15], rs2 = insn[24:20];
    wire use_a, use_b, use_imm, load, store, branch, jal, jalr, legal;
    wire taken, misaligned;

    decode7 decode (
        .insn(insn), .imm(imm), .rd(rd), .use_a(use_a), .use_b(use_b),
        .use_imm(use_imm), .load(load), .store(store), .branch(branch),
        .jal(jal), .jalr(jalr), .legal(legal)
    );
    regfile7 rf (
        .clk(clk), .rst(rst), .rs1(rs1), .rs2(rs2),
        .write(retire_valid), .rd(w_rd), .data(w_data), .a(rf_a), .b(rf_b)
    );

    // Decide at ID which producer will be newest when the consumer reaches EX.
    // An adjacent LW holds the consumer until MEM2 can supply the SRAM word.
    function automatic [3:0] bypass(input [4:0] src, ex, mem1, mem2);
        if      (src == 0)    bypass = 4'b0000;
        else if (src == ex)   bypass = 4'b0001;
        else if (src == mem1) bypass = 4'b0010;
        else if (src == mem2) bypass = 4'b0100;
        else                  bypass = 4'b1000;
    endfunction
    wire [4:0] ex_dst = x_valid ? x_rd : 0;
    wire [4:0] m1_dst = m_valid ? m_rd : 0;
    wire [4:0] m2_dst = q_valid ? q_rd : 0;
    wire stall = d_valid && x_valid && x_load && x_rd != 0 &&
                 ((use_a && rs1 == x_rd) || (use_b && rs2 == x_rd));
    wire [31:0] m2_value = q_load ? dm_rdata : q_result;
    wire [31:0] a = ({32{sel_a[0]}} & m_result) | ({32{sel_a[1]}} & m2_value) |
                    ({32{sel_a[2]}} & w_data)   | ({32{sel_a[3]}} & x_a);
    wire [31:0] b = ({32{sel_b[0]}} & m_result) | ({32{sel_b[1]}} & m2_value) |
                    ({32{sel_b[2]}} & w_data)   | ({32{sel_b[3]}} & x_b);
    execute7 execute (
        .a(a), .b(b), .imm(x_imm), .seq_pc(x_seq), .direct_target(x_target),
        .f3(x_f3), .alt(x_alt), .use_imm(x_use_imm), .load(x_load),
        .store(x_store), .branch(x_branch), .jal(x_jal), .jalr(x_jalr),
        .result(result), .target(target), .taken(taken), .misaligned(misaligned)
    );

    wire trap = x_valid && (!x_legal || misaligned);
    wire control = x_valid && !trap && (x_branch || x_jal || x_jalr);
    wire [31:0] actual = taken ? target : x_seq;
    wire redirect = x_valid && !trap && x_pred != actual;
    predictor7 predict (
        .clk(clk), .rst(rst), .pc(pc), .next_pc(predicted),
        .update(control), .ex_pc(x_pc), .taken(taken), .target(target)
    );

    // IF1 launches a request, IF2 pairs the response with the saved prediction.
    // The SRAM holds its last response whenever im_read is low.
    assign im_addr = pc[11:2];
    assign im_read = !rst && !stopping && !trap && !redirect && !stall;
    always @(posedge clk) begin
        if (rst) begin
            pc <= RESET_PC;
            stopping <= 0;
            f_valid <= 0;
            d_valid <= 0;
            x_valid <= 0;
        end else if (stopping || trap || redirect) begin
            if (trap) stopping <= 1;
            if (redirect) pc <= actual;
            f_valid <= 0;
            d_valid <= 0;
            x_valid <= 0;
        end else if (stall) begin
            x_valid <= 0;
        end else begin
            pc <= predicted;
            f_valid <= 1;
            f_pc <= pc;
            f_pred <= predicted;
            d_valid <= f_valid;
            d_pc <= f_pc;
            d_pred <= f_pred;
            insn <= im_data;
            x_valid <= d_valid;
        end
    end

    // Validity alone kills a younger instruction. Data registers need no reset.
    always @(posedge clk) begin
        x_pc <= d_pc;
        x_pred <= d_pred;
        x_seq <= d_pc + 32'd4;
        x_target <= d_pc + imm;
        x_a <= rf_a;
        x_b <= rf_b;
        sel_a <= bypass(rs1, ex_dst, m1_dst, m2_dst);
        sel_b <= bypass(rs2, ex_dst, m1_dst, m2_dst);
        x_imm <= imm;
        x_rd <= rd;
        x_alt <= insn[30];
        x_f3 <= insn[14:12];
        x_use_imm <= use_imm;
        x_load <= load;
        x_store <= store;
        x_branch <= branch;
        x_jal <= jal;
        x_jalr <= jalr;
        x_legal <= legal;
    end

    // MEM1 sends exactly one request for each valid LW/SW. MEM2 consumes Q.
    assign dm_read = !rst && m_valid && m_load;
    assign dm_write = !rst && m_valid && m_store;
    assign dm_addr = m_result[11:2];
    assign dm_wdata = m_data;
    always @(posedge clk) begin
        m_pc <= x_pc;
        m_result <= result;
        m_data <= b;
        m_load <= x_load;
        m_store <= x_store;
        m_rd <= x_rd;
        q_pc <= m_pc;
        q_result <= m_result;
        q_load <= m_load;
        q_rd <= m_rd;
        w_rd <= q_rd;
        w_data <= m2_value;
        if (!fault) w_pc <= q_pc;
        if (rst) begin
            m_valid <= 0;
            q_valid <= 0;
            w_valid <= 0;
            m_fault <= 0;
            q_fault <= 0;
            fault <= 0;
        end else begin
            m_valid <= x_valid && !trap;
            q_valid <= m_valid;
            w_valid <= q_valid;
            m_fault <= trap;
            q_fault <= m_fault;
            if (q_fault) fault <= 1;
        end
    end
    // On a fault the oldest rejected PC remains visible until reset.
    assign retire_valid = !rst && w_valid;
    assign retire_pc = w_pc;
    assign retire_rd = w_rd;
    assign retire_data = w_rd != 0 ? w_data : 0;
endmodule
