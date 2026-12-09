#include "b2_engine.h"
#include <float.h>
#include <math.h>
#include <string.h>
static float arena[B2_ARENA_FLOATS];
#if defined(__GNUC__)
__attribute__((weak))
#endif
void b2_yield(void) {
}
size_t b2_arena_bytes(void) { return sizeof(arena); }
static uint32_t u32(const uint8_t *p) {
  return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) |
         ((uint32_t)p[3] << 24);
}
static int count(const b2_model *m, int i, uint32_t n) { return m->n[i] == n; }
int b2_load(b2_model *m, const void *data, size_t bytes) {
  const uint8_t *p = data;
  uint32_t endian = 1;
  memset(m, 0, sizeof(*m));
  if (*(uint8_t *)&endian != 1 || sizeof(float) != 4 || bytes < 1024 ||
      bytes > 384 * 1024 - 64 || memcmp(p, "TIC3B2\0\0", 8) ||
      u32(p + 8) != 1 || u32(p + 16) != bytes || u32(p + 20) != 64)
    return -1;
  m->id = u32(p + 12);
  m->bytes = (uint32_t)bytes;
  if (m->id < 1 || m->id > 6)
    return -2;
  for (int s = 0; s < 64; s++) {
    uint32_t off = u32(p + 64 + s * 8), n = u32(p + 68 + s * 8);
    if (!n)
      continue;
    if (off < 1024 || off % 4 || off > bytes || n > (bytes - off) / 4)
      return -3;
    m->f[s] = (const float *)(p + off);
    m->i[s] = (const int32_t *)(p + off);
    m->n[s] = n;
  }
  if (!count(m, 2, 3) || !count(m, 3, 3) || !count(m, 4, 6))
    return -4;
  if (m->id <= 3 && (!count(m, 0, 35) || !count(m, 1, 35)))
    return -4;
  if (m->id == 1 && (!count(m, 5, 175) || !count(m, 6, 175) || !count(m, 7, 5)))
    return -4;
  if (m->id == 2) {
    uint32_t n = m->n[14] / 35;
    if (!n || n > 1024 || !count(m, 14, n * 35) || !count(m, 15, n * 4) ||
        !count(m, 16, 10) || !count(m, 17, 5) || !count(m, 18, 1))
      return -4;
    int sum = 0;
    for (int i = 0; i < 5; i++) {
      if (m->i[17][i] < 0)
        return -4;
      sum += m->i[17][i];
    }
    if (sum != (int)n)
      return -4;
  }
  if (m->id == 3) {
    uint32_t n = m->n[8];
    if (!n || n > 100000 || !count(m, 9, n) || !count(m, 10, n) ||
        !count(m, 11, n) || !count(m, 12, n * 5) || !m->n[13])
      return -4;
    for (uint32_t k = 0; k < n; k++) {
      int f = m->i[8][k];
      if (f < 0)
        continue;
      if (f >= 35 || m->i[10][k] < 0 || m->i[11][k] < 0 ||
          m->i[10][k] >= (int)n || m->i[11][k] >= (int)n)
        return -4;
    }
    for (uint32_t k = 0; k < m->n[13]; k++)
      if (m->i[13][k] < 0 || m->i[13][k] >= (int)n)
        return -4;
  }
  if (m->id == 4 || m->id == 6) {
    int ci = 3, co = 16;
    for (int b = 0; b < 3; b++, ci = co, co *= 2) {
      int s = 20 + b * 6;
      if (!count(m, s, 9 * ci * co))
        return -4;
      for (int j = 1; j < 6; j++)
        if (!count(m, s + j, co))
          return -4;
    }
    if (!count(m, 38, 4096) || !count(m, 39, 64))
      return -4;
  }
  if (m->id == 5 || m->id == 6) {
    if (!count(m, 42, 768) || !count(m, 43, 16384) || !count(m, 44, 256) ||
        !count(m, 45, 8192) || !count(m, 46, 4096) || !count(m, 47, 128) ||
        !count(m, 48, 1024) || !count(m, 49, 32))
      return -4;
  }
  if (m->id == 4 && (!count(m, 40, 320) || !count(m, 41, 5)))
    return -4;
  if (m->id == 5 && (!count(m, 50, 160) || !count(m, 51, 5)))
    return -4;
  if (m->id == 6 && (!count(m, 52, 6144) || !count(m, 53, 64) ||
                     !count(m, 54, 320) || !count(m, 55, 5)))
    return -4;
  return 0;
}
static int argmax(const float *v) {
  int k = 0;
  for (int j = 1; j < 5; j++)
    if (v[j] > v[k])
      k = j;
  return k;
}
static void softmax(float *v) {
  float s = 0, m = v[argmax(v)];
  for (int j = 0; j < 5; j++) {
    v[j] = expf(v[j] - m);
    s += v[j];
  }
  for (int j = 0; j < 5; j++)
    v[j] /= s;
}
/* Pairwise summation improves float32 accumulation without using double. */
static float sum(const float *v, int n) {
  if (n <= 16) {
    float x = 0;
    for (int i = 0; i < n; i++)
      x += v[i];
    return x;
  }
  int k = n / 2;
  return sum(v, k) + sum(v + k, n - k);
}
/* The official captures separate Quieto from active classes using the
 * temporal standard deviation of |XYZ|. Magnitude is rotation invariant. */
int b2_is_quiet(const float *v) {
  float mean = 0.0f, squares = 0.0f;
  for (int t = 0; t < 400; t++) {
    float x = v[t * 3], y = v[t * 3 + 1], z = v[t * 3 + 2];
    mean += sqrtf(x * x + y * y + z * z);
  }
  mean /= 400.0f;
  for (int t = 0; t < 400; t++) {
    float x = v[t * 3], y = v[t * 3 + 1], z = v[t * 3 + 2];
    float d = sqrtf(x * x + y * y + z * z) - mean;
    squares += d * d;
  }
  float sd = sqrtf(squares / 400.0f);
  return mean >= 0.80f && mean <= 1.20f && sd <= 0.04f;
}
void b2_features(const float *v, float *feat) {
  float *ch = arena, *tmp = arena + 400, *ct = arena + 800, *st = arena + 1200;
  const float pi = 3.14159265358979323846f;
  for (int t = 0; t < 400; t++) {
    ct[t] = cosf(2.0f * pi * (float)t / 400.0f);
    st[t] = sinf(2.0f * pi * (float)t / 400.0f);
  }
  int f = 0;
  for (int c = 0; c < 4; c++) {
    for (int t = 0; t < 400; t++)
      ch[t] = c < 3 ? v[t * 3 + c]
                    : sqrtf(v[t * 3] * v[t * 3] + v[t * 3 + 1] * v[t * 3 + 1] +
                            v[t * 3 + 2] * v[t * 3 + 2]);
    float mean = sum(ch, 400) / 400.0f, mn = ch[0], mx = ch[0];
    for (int t = 0; t < 400; t++) {
      tmp[t] = ch[t] * ch[t];
      if (ch[t] < mn)
        mn = ch[t];
      if (ch[t] > mx)
        mx = ch[t];
    }
    float rms = sqrtf(sum(tmp, 400) / 400.0f);
    for (int t = 0; t < 400; t++) {
      float d = ch[t] - mean;
      tmp[t] = d * d;
    }
    float sd = sqrtf(sum(tmp, 400) / 400.0f), energy = 0, best = -1;
    int bestk = 0;
    for (int k = 0; k <= 200; k++) {
      float re = 0, im = 0;
      int idx = 0;
      for (int t = 0; t < 400; t++) {
        float x = ch[t] - mean;
        re += x * ct[idx];
        im -= x * st[idx];
        idx += k;
        if (idx >= 400)
          idx -= 400;
      }
      float mag = re * re + im * im;
      energy += mag;
      if (mag > best) {
        best = mag;
        bestk = k;
      }
      if (k % 32 == 0)
        b2_yield();
    }
    feat[f++] = mean;
    feat[f++] = sd;
    feat[f++] = mn;
    feat[f++] = mx;
    feat[f++] = mx - mn;
    feat[f++] = rms;
    feat[f++] = (float)bestk * 0.5f;
    feat[f++] = energy / 400.0f;
  }
  float means[3], cov[3][3] = {{0}};
  for (int a = 0; a < 3; a++) {
    for (int t = 0; t < 400; t++)
      tmp[t] = v[t * 3 + a];
    means[a] = sum(tmp, 400) / 400.0f;
  }
  for (int a = 0; a < 3; a++)
    for (int b = a; b < 3; b++) {
      for (int t = 0; t < 400; t++)
        tmp[t] = (v[t * 3 + a] - means[a]) * (v[t * 3 + b] - means[b]);
      cov[a][b] = sum(tmp, 400);
    }
  for (int a = 0; a < 2; a++)
    for (int b = a + 1; b < 3; b++) {
      float den = sqrtf(cov[a][a] * cov[b][b]);
      float x = den > 0 ? cov[a][b] / den : 0;
      feat[f++] = fminf(1.0f, fmaxf(-1.0f, x));
    }
}
void b2_gaf(const b2_model *m, const float *v, float *img) {
  float phi[32];
  for (int e = 0; e < 3; e++) {
    int start = 0;
    for (int j = 0; j < 32; j++) {
      int n = 12 + (j < 16);
      float s = 0;
      for (int k = 0; k < n; k++)
        s += v[(start + k) * 3 + e];
      start += n;
      float x = (s / (float)n - m->f[4][e * 2]) /
                (m->f[4][e * 2 + 1] - m->f[4][e * 2] + 1e-8f);
      phi[j] = acosf(fminf(1.0f, fmaxf(0.0f, x)));
    }
    for (int i = 0; i < 32; i++)
      for (int j = 0; j < 32; j++)
        img[(i * 32 + j) * 3 + e] = cosf(phi[i] + phi[j]);
  }
}
static void dense(const float *x, int ni, const float *w, const float *b,
                  float *out, int no, int relu) {
  memcpy(out, b, no * 4);
  for (int i = 0; i < ni; i++) {
    float xi = x[i];
    for (int j = 0; j < no; j++)
      out[j] += xi * w[i * no + j];
  }
  if (relu)
    for (int j = 0; j < no; j++)
      out[j] = fmaxf(0, out[j]);
}
static void cnn(const b2_model *m, const float *v, float *emb) {
  float *img = arena, *a = arena + 3072, *b = arena + 3072 + 16384;
  b2_gaf(m, v, img);
  const float *in = img;
  int h = 32, ci = 3;
  for (int layer = 0; layer < 3; layer++) {
    int co = 16 << layer, s = 20 + layer * 6;
    const float *w = m->f[s], *bias = m->f[s + 1];
    for (int y = 0; y < h; y++) {
      for (int x = 0; x < h; x++) {
        float *o = a + (y * h + x) * co;
        memcpy(o, bias, co * 4);
        for (int ky = 0; ky < 3; ky++) {
          int yy = y + ky - 1;
          if (yy < 0 || yy >= h)
            continue;
          for (int kx = 0; kx < 3; kx++) {
            int xx = x + kx - 1;
            if (xx < 0 || xx >= h)
              continue;
            const float *pixel = in + (yy * h + xx) * ci;
            const float *kk = w + (ky * 3 + kx) * ci * co;
            for (int c = 0; c < ci; c++) {
              float z = pixel[c];
              for (int j = 0; j < co; j++)
                o[j] += z * kk[c * co + j];
            }
          }
        }
        for (int j = 0; j < co; j++)
          o[j] = fmaxf(0.0f, (o[j] - m->f[s + 4][j]) /
                                     sqrtf(m->f[s + 5][j] + 0.001f) *
                                     m->f[s + 2][j] +
                                 m->f[s + 3][j]);
      }
      if (y % 8 == 0)
        b2_yield();
    }
    int nh = h / 2;
    for (int y = 0; y < nh; y++)
      for (int x = 0; x < nh; x++)
        for (int c = 0; c < co; c++) {
          float z = -FLT_MAX;
          for (int dy = 0; dy < 2; dy++)
            for (int dx = 0; dx < 2; dx++)
              z = fmaxf(z, a[((y * 2 + dy) * h + x * 2 + dx) * co + c]);
          b[(y * nh + x) * co + c] = z;
        }
    in = b;
    h = nh;
    ci = co;
  }
  float gap[64] = {0};
  for (int p = 0; p < 16; p++)
    for (int c = 0; c < 64; c++)
      gap[c] += b[p * 64 + c];
  for (int c = 0; c < 64; c++)
    gap[c] /= 16.0f;
  dense(gap, 64, m->f[38], m->f[39], emb, 64, 1);
}
static float sigmoid(float x) { return 1.0f / (1.0f + expf(-x)); }
static void step(const float *x, int ni, float *h, float *c, int u,
                 const float *w, const float *r, const float *bias) {
  float z[256];
  memcpy(z, bias, u * 16);
  for (int i = 0; i < ni; i++)
    for (int j = 0; j < u * 4; j++)
      z[j] += x[i] * w[i * u * 4 + j];
  for (int i = 0; i < u; i++)
    for (int j = 0; j < u * 4; j++)
      z[j] += h[i] * r[i * u * 4 + j];
  for (int j = 0; j < u; j++) {
    c[j] = sigmoid(z[u + j]) * c[j] + sigmoid(z[j]) * tanhf(z[2 * u + j]);
    h[j] = sigmoid(z[3 * u + j]) * tanhf(c[j]);
  }
}
static void lstm(const b2_model *m, const float *v, float *emb) {
  float h1[64] = {0}, c1[64] = {0}, h2[32] = {0}, c2[32] = {0};
  for (int t = 0; t < 400; t++) {
    float x[3];
    for (int e = 0; e < 3; e++)
      x[e] = (v[t * 3 + e] - m->f[2][e]) / m->f[3][e];
    step(x, 3, h1, c1, 64, m->f[42], m->f[43], m->f[44]);
    step(h1, 64, h2, c2, 32, m->f[45], m->f[46], m->f[47]);
    if (t % 32 == 0)
      b2_yield();
  }
  dense(h2, 32, m->f[48], m->f[49], emb, 32, 1);
}
int b2_predict(const b2_model *m, const float *v, float out[5]) {
  if (b2_is_quiet(v)) {
    memset(out, 0, 5 * sizeof(float));
    out[4] = 1.0f;
    return 4;
  }
  if (m->id <= 3) {
    float f[35], x[35];
    b2_features(v, f);
    for (int i = 0; i < 35; i++)
      x[i] = (f[i] - m->f[0][i]) / m->f[1][i];
    if (m->id == 1) {
      for (int c = 0; c < 5; c++) {
        float s = m->f[7][c];
        for (int i = 0; i < 35; i++) {
          float var = m->f[6][c * 35 + i], d = x[i] - m->f[5][c * 35 + i];
          s -= 0.5f * logf(6.283185307179586f * var) + 0.5f * d * d / var;
        }
        out[c] = s;
      }
      int k = argmax(out);
      softmax(out);
      return k;
    }
    if (m->id == 3) {
      memset(out, 0, 20);
      for (uint32_t t = 0; t < m->n[13]; t++) {
        int n = m->i[13][t];
        uint32_t steps = 0;
        while (m->i[8][n] >= 0) {
          if (++steps > m->n[8])
            return -1;
          n = f[m->i[8][n]] <= m->f[9][n] ? m->i[10][n] : m->i[11][n];
        }
        for (int c = 0; c < 5; c++)
          out[c] += m->f[12][n * 5 + c];
      }
      for (int c = 0; c < 5; c++)
        out[c] /= (float)m->n[13];
      return argmax(out);
    }
    float *kernel = arena;
    int ns = (int)m->n[14] / 35;
    for (int s = 0; s < ns; s++) {
      float d2 = 0;
      for (int i = 0; i < 35; i++) {
        float d = x[i] - m->f[14][s * 35 + i];
        d2 += d * d;
      }
      kernel[s] = expf(-m->f[18][0] * d2);
    }
    int start[5] = {0}, votes[5] = {0}, p = 0;
    float conf[5] = {0};
    for (int c = 1; c < 5; c++)
      start[c] = start[c - 1] + m->i[17][c - 1];
    for (int i = 0; i < 5; i++)
      for (int j = i + 1; j < 5; j++, p++) {
        float d = m->f[16][p];
        for (int k = 0; k < m->i[17][i]; k++)
          d += m->f[15][(j - 1) * ns + start[i] + k] * kernel[start[i] + k];
        for (int k = 0; k < m->i[17][j]; k++)
          d += m->f[15][i * ns + start[j] + k] * kernel[start[j] + k];
        votes[d > 0 ? i : j]++;
        conf[i] += d;
        conf[j] -= d;
      }
    int k = 0;
    for (int c = 0; c < 5; c++) {
      out[c] = (float)votes[c] + conf[c] / (3.0f * (fabsf(conf[c]) + 1.0f));
      if (votes[c] > votes[k])
        k = c;
    }
    return k;
  }
  float emb[96], d[64];
  if (m->id == 4 || m->id == 6)
    cnn(m, v, emb);
  if (m->id == 5)
    lstm(m, v, emb);
  if (m->id == 6)
    lstm(m, v, emb + 64);
  if (m->id == 4)
    dense(emb, 64, m->f[40], m->f[41], out, 5, 0);
  else if (m->id == 5)
    dense(emb, 32, m->f[50], m->f[51], out, 5, 0);
  else {
    dense(emb, 96, m->f[52], m->f[53], d, 64, 1);
    dense(d, 64, m->f[54], m->f[55], out, 5, 0);
  }
  softmax(out);
  return argmax(out);
}
