// 4-bit synchronous up counter with enable and synchronous reset
module counter4 (
    input        clk,
    input        rst,     // synchronous, active high
    input        en,
    output reg [3:0] count
);

    always @(posedge clk) begin
        if (rst)                 // reset case
            count <= 4'b0000;
        else if (en)             // enable case
            count <= count + 1;
    end

endmodule