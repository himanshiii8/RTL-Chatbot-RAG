// 8-bit LFSR pseudo-random pattern generator with enable and synchronous reset
module lfsr8 (
    input        clk,
    input        rst,     // synchronous, active high
    input        en,
    output reg [7:0] lfsr
);

    always @(posedge clk) begin
        if (rst)
            lfsr <= 8'h01;                         // never all zeros
        else if (en)
            lfsr <= {lfsr[6:0], lfsr[7] ^ lfsr[5] ^ lfsr[4] ^ lfsr[3]};   // shift left, feedback enters at bit 0
    end

endmodule