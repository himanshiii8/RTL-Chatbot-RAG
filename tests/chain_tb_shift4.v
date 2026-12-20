`timescale 1ns/1ps
module chain_tb;
    reg clk = 0, rst = 1, en = 0, din = 0;
    reg scan_in = 0, scan_en = 0;
    wire scan_out;
    wire [3:0] q;

    shift4_scan dut (.clk(clk), .rst(rst), .en(en), .din(din),
                     .scan_in(scan_in), .scan_en(scan_en),
                     .scan_out(scan_out), .q(q));

    always #5 clk = ~clk;

    localparam N = 4;                    // chain length = number of flops
    reg [7:0] pattern = 8'b10110010;     // test pattern, sent MSB first
    integer i, j, errors;

    initial begin
        errors = 0;
        #12 rst = 0;                     // release reset
        scan_en = 1;                     // shift mode
        for (i = 0; i < 8 + N; i = i + 1) begin
            scan_in = (i < 8) ? pattern[7-i] : 1'b0;   // pattern, then zeros to flush
            @(posedge clk); #1;
            j = i - (N - 1);             // which pattern bit should be at scan_out now
            if (j >= 0 && j < 8) begin
                if (scan_out !== pattern[7-j]) errors = errors + 1;
            end
        end
        if (errors == 0) $display("CHAIN TEST PASS");
        else             $display("CHAIN TEST FAIL: %0d mismatches", errors);
        $finish;
    end
endmodule