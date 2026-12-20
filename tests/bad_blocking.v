module bad_blocking (
    input clk,
    input d,
    output reg q2
);
    reg q1;
    always @(posedge clk) begin
        q1 = d;
        q2 = q1;
    end
endmodule