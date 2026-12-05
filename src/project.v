// TinyTapeout wrapper for the ternary convolution processor (see docs/spec.md)
`default_nettype none
module tt_um_ccen621_5tap (
  input  wire [7:0] ui_in,    // DATA: weight byte or activation
  output wire [7:0] uo_out,   // Y: saturated 8-bit result (hi_sel=0) or y >>> 8 (hi_sel=1)
  input  wire [7:0] uio_in,   // [0]=load_w [1]=strobe [2]=clear [3]=hi_sel
  output wire [7:0] uio_out,  // [4]=out_valid [5]=sat [6]=all_skip [7]=w_ready
  output wire [7:0] uio_oe,   // 8'hF0
  input  wire       ena, clk, rst_n
);
  localparam TAPS = 5, ACC_W = 12;   // 5-tap what-if (release p9-rc1 uses 3)
  wire signed [ACC_W-1:0] y;
  wire out_valid, all_skip, w_ready;

  ternary_conv #(.TAPS(TAPS), .ACC_W(ACC_W)) core (
    .clk(clk), .rst_n(rst_n), .load_w(uio_in[0]), .strobe(uio_in[1]), .clear(uio_in[2]),
    .din(ui_in), .y(y), .out_valid(out_valid), .all_skip(all_skip), .w_ready(w_ready));

  wire pos_sat = (y >  $signed(ACC_W'(127)));
  wire neg_sat = (y < -$signed(ACC_W'(128)));
  wire [7:0] y_sat = pos_sat ? 8'h7F : neg_sat ? 8'h80 : y[7:0];
  wire signed [ACC_W-1:0] y_hi = y >>> 8;

  assign uo_out  = uio_in[3] ? y_hi[7:0] : y_sat;
  assign uio_out = {w_ready, all_skip, pos_sat | neg_sat, out_valid, 4'b0000};
  assign uio_oe  = 8'hF0;

  wire _unused = &{ena, uio_in[7:4], y_hi[ACC_W-1:8], 1'b0};
endmodule
`default_nettype wire
