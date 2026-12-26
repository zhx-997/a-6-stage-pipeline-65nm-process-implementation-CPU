module regfile7 (
    input wire clk, rst,
    input wire [4:0] rs1, rs2,
    input wire write,
    input wire [4:0] rd,
    input wire [31:0] data,
    output wire [31:0] a, b
);
    reg [31:0] regs [1:31];
    reg [31:1] written;
    wire commit = write && rd != 0;
    always @(posedge clk) begin
        if (rst) written <= 0;
        else if (commit) begin
            written[rd] <= 1;
            regs[rd] <= data;
        end
    end
    // WB and ID sample the same edge. A reset invalidates all 31 words.
    assign a = commit && rd == rs1 ? data :
               (rs1 != 0 && written[rs1]) ? regs[rs1] : 0;
    assign b = commit && rd == rs2 ? data :
               (rs2 != 0 && written[rs2]) ? regs[rs2] : 0;
endmodule
