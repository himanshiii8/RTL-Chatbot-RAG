`timescale 1ns/1ps
module counter4_tb;
    reg clk = 0;
    reg rst = 1;
    reg en  = 0;
    wire [3:0] count;

    // connect the counter under test
    counter4 dut (.clk(clk), .rst(rst), .en(en), .count(count));

    // clock: flip every 5 ns, so the period is 10 ns
    always #5 clk = ~clk;

    initial begin
        #12 rst = 0;          // release reset after a short time
        #10 en  = 1;          // start counting
        #100;                 // let it run for about 10 clock cycles
        $display("count = %d", count);
        $finish;
    end
endmodule