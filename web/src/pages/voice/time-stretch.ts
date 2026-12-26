// Speech faster or slower at the same pitch (WSOLA): short overlapping pieces are
// taken from the original at one pace and laid down at another. Each piece is shifted
// a little to where it continues the one before best, so the voice stays smooth.

const PIECE_S = 0.03;
const SEEK_S = 0.01;
/** Pieces are compared at this many samples a second, and shifted in steps half that
 * fine: enough for speech, and quick on a phone, which plays at 48 kHz. */
const COMPARE_RATE = 4000;

export function stretch(input: Float32Array, rate: number, speed: number): Float32Array<ArrayBuffer> {
  const half = Math.round((rate * PIECE_S) / 2);
  const piece = half * 2;
  const seek = Math.round(rate * SEEK_S);
  if (speed === 1 || input.length < piece + seek) return new Float32Array(input);
  const pieces = Math.ceil(input.length / speed / half);
  const out = new Float32Array((pieces + 1) * half);
  const at = (i: number) => (i >= 0 && i < input.length ? input[i] : 0);
  let from = 0;
  for (let n = 0; n < pieces; n++) {
    if (n > 0) from = closest(input, from + half, Math.round(n * half * speed), seek, half, Math.max(1, Math.round(rate / COMPARE_RATE)));
    for (let i = 0; i < piece; i++) {
      // A Hann window: two of them, half a piece apart, add up to one.
      const fade = n === 0 && i < half ? 1 : 0.5 - 0.5 * Math.cos((2 * Math.PI * i) / piece);
      out[n * half + i] += at(from + i) * fade;
    }
  }
  return out.slice(0, Math.min(out.length, Math.round(input.length / speed)));
}

/** Where near `wanted` the sound is most like what naturally comes next at `next`. */
function closest(input: Float32Array, next: number, wanted: number, seek: number, length: number, stride: number): number {
  const step = Math.max(1, stride >> 1);
  const last = Math.min(wanted + seek, input.length - length);
  if (next + length > input.length) return wanted; // the end: nothing left to match
  let best = wanted;
  let bestScore = -Infinity;
  for (let start = Math.max(0, wanted - seek); start <= last; start += step) {
    let product = 0;
    let energy = 1e-9;
    for (let i = 0; i < length; i += stride) {
      const a = input[start + i];
      product += a * input[next + i];
      energy += a * a;
    }
    const score = product / Math.sqrt(energy);
    if (score > bestScore) {
      bestScore = score;
      best = start;
    }
  }
  return best;
}
