// 4-bit serial-in shift register with enable and synchronous reset
module shift4 (
    input        clk,
    input        rst,     // synchronous, active high
    input        en,
    input        din,     // serial data in
    output reg [3:0] q
);

    always @(posedge clk) begin
        if (rst)
            q <= 4'b0000;
        else if (en)
            q <= {q[2:0], din};   // shift left, new bit enters at the right
    end

endmodule