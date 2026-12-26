// Competition ISA. Reject reserved funct fields before they reach a write port.
module decode7 (
    input  wire [31:0] insn,
    output reg  [31:0] imm,
    output reg  [4:0]  rd,
    output reg         use_a, use_b, use_imm,
    output reg         load, store, branch, jal, jalr,
    output reg         legal
);
    wire [2:0] f3 = insn[14:12];
    wire [6:0] f7 = insn[31:25];
    always @* begin
        imm = {{20{insn[31]}}, insn[31:20]};
        rd = insn[11:7];
        use_a = 1;
        use_b = 0;
        use_imm = 0;
        load = 0;
        store = 0;
        branch = 0;
        jal = 0;
        jalr = 0;
        legal = 0;
        case (insn[6:0])
            7'b0110011: begin
                use_b = 1;
                case (f3)
                    3'b000, 3'b101: legal = (f7 == 0 || f7 == 7'h20);
                    3'b001, 3'b100, 3'b110, 3'b111: legal = (f7 == 0);
                    default: legal = 0;
                endcase
            end
            7'b0010011: begin
                use_imm = 1;
                case (f3)
                    3'b000, 3'b100, 3'b110: legal = 1;
                    3'b001: legal = (f7 == 0);
                    3'b101: legal = (f7 == 0 || f7 == 7'h20);
                    default: legal = 0;
                endcase
            end
            7'b0000011: begin
                load = 1;
                legal = (f3 == 3'b010);
            end
            7'b0100011: begin
                store = 1;
                use_b = 1;
                rd = 0;
                imm = {{20{insn[31]}}, insn[31:25], insn[11:7]};
                legal = (f3 == 3'b010);
            end
            7'b1100011: begin
                branch = 1;
                use_b = 1;
                rd = 0;
                imm = {{19{insn[31]}}, insn[31], insn[7], insn[30:25], insn[11:8], 1'b0};
                legal = (f3 == 0 || f3 == 1);
            end
            7'b1101111: begin
                jal = 1;
                use_a = 0;
                imm = {{11{insn[31]}}, insn[31], insn[19:12], insn[20], insn[30:21], 1'b0};
                legal = 1;
            end
            7'b1100111: begin
                jalr = 1;
                legal = (f3 == 0);
            end
            default: legal = 0;
        endcase
    end
endmodule
