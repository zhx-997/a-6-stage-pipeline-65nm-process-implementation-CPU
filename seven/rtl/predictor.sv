// One entry stores a word-aligned target, PC tag and last direction.
module predictor7 (
    input  wire clk, rst,
    input  wire [31:0] pc,
    output wire [31:0] next_pc,
    input  wire update, taken,
    input  wire [31:0] ex_pc, target
);
    reg [26:0] tag [0:7];
    reg [29:0] dest [0:7];
    reg [7:0] direction;
    wire [2:0] index = pc[4:2];
    wire [2:0] slot = ex_pc[4:2];
    // A cold entry and a last-not-taken entry both choose PC + 4.
    wire hit = direction[index] && tag[index] == pc[31:5];
    assign next_pc = hit ? {dest[index], 2'b00} : pc + 32'd4;
    always @(posedge clk) begin
        if (rst) direction <= 0;
        else if (update) begin
            direction[slot] <= taken;
            tag[slot] <= ex_pc[31:5];
            dest[slot] <= target[31:2];
        end
    end
endmodule
