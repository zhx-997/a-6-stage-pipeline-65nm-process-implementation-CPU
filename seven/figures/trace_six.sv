`timescale 1ns/1ps
// Observe the original testbench without adding ports or logic to the core.
module trace_six;
    tb_six test();
    wire [31:0] x28 = test.dut.U_RF.register[28];
    initial begin
        $dumpfile("build/six.vcd");
        $dumpvars(1, x28, test.dut, test.dut.U_ControlUnit, test.dut.U_IM, test.dut.U_DM);
    end
endmodule
