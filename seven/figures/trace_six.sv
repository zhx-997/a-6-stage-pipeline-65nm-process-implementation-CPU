`timescale 1ns/1ps
// Observe the original testbench without adding ports or logic to the core.
module trace_six;
    tb_six test();
    initial begin
        $dumpfile("build/six.vcd");
        $dumpvars(1, test.dut.U_ControlUnit);
    end
endmodule
