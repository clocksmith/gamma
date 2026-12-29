#if defined(__APPLE__)
#define _DARWIN_C_SOURCE
#endif
#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/resource.h>

static uint64_t now_ns(clockid_t clk) {
  struct timespec ts;
  if (clock_gettime(clk, &ts) != 0) {
    return 0;
  }
  return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

static int starts_with(const uint8_t *buf, size_t n, size_t pos, const char *lit, size_t lit_len) {
  if (pos + lit_len > n) {
    return 0;
  }
  return memcmp(buf + pos, lit, lit_len) == 0;
}

static int is_alpha(uint8_t b) {
  return (b >= 'A' && b <= 'Z') || (b >= 'a' && b <= 'z');
}

static int is_word_char(uint8_t b) {
  return is_alpha(b) || b == '_';
}

typedef struct {
  size_t block_bytes;
  double h1_bpb;
  double h2_bpb;
  double unique_bytes_ratio;
  double ascii_printable_ratio;
  double utf8_multibyte_ratio;
  double whitespace_ratio;
  double digit_ratio;
  double upper_ratio;
  double newline_ratio;
  double zero_byte_ratio;
  double run_len_ratio;
  double markup_delim_ratio;
  double xml_wiki_token_per_kb;
  double word_token_per_kb;
  double repeat_4b_4k;
  double repeat_4b_64k;
  double repeat_4b_512k;
  double repeat_8b_64k;
  uint64_t extract_wall_ns;
  uint64_t extract_cpu_ns;
} BlockFeatures;

static int compute_features(const uint8_t *buf, size_t n, BlockFeatures *out) {
  memset(out, 0, sizeof(*out));
  out->block_bytes = n;

  uint64_t wall0 = now_ns(CLOCK_MONOTONIC);
  uint64_t cpu0 = now_ns(CLOCK_PROCESS_CPUTIME_ID);

  if (n == 0) {
    out->extract_wall_ns = now_ns(CLOCK_MONOTONIC) - wall0;
    out->extract_cpu_ns = now_ns(CLOCK_PROCESS_CPUTIME_ID) - cpu0;
    return 0;
  }

  uint32_t uni[256];
  uint32_t prev_totals[256];
  memset(uni, 0, sizeof(uni));
  memset(prev_totals, 0, sizeof(prev_totals));

  uint32_t *bi = (uint32_t *)calloc(65536U, sizeof(uint32_t));
  uint32_t *pos4 = (uint32_t *)calloc(65536U, sizeof(uint32_t));
  if (!bi || !pos4) {
    free(bi);
    free(pos4);
    return -1;
  }

  uint64_t ascii_printable = 0;
  uint64_t utf8_multi = 0;
  uint64_t whitespace = 0;
  uint64_t digits = 0;
  uint64_t uppers = 0;
  uint64_t newlines = 0;
  uint64_t zeros = 0;
  uint64_t run_eq = 0;
  uint64_t markup_delims = 0;
  uint64_t xml_wiki_tokens = 0;
  uint64_t word_tokens = 0;

  uint64_t hit4_4k = 0;
  uint64_t hit4_64k = 0;
  uint64_t hit4_512k = 0;
  uint64_t hit8_64k = 0;

  size_t word_run = 0;
  int in_word = 0;

  for (size_t i = 0; i < n; i++) {
    uint8_t b = buf[i];
    uni[b]++;

    if (i > 0) {
      uint8_t p = buf[i - 1];
      bi[((size_t)p << 8) | b]++;
      prev_totals[p]++;
      if (b == p) {
        run_eq++;
      }
    }

    if (b >= 32 && b <= 126) {
      ascii_printable++;
    }
    if (b >= 128) {
      utf8_multi++;
    }
    if (b == ' ' || b == '\t' || b == '\n' || b == '\r') {
      whitespace++;
    }
    if (b >= '0' && b <= '9') {
      digits++;
    }
    if (b >= 'A' && b <= 'Z') {
      uppers++;
    }
    if (b == '\n') {
      newlines++;
    }
    if (b == 0) {
      zeros++;
    }
    if (b == '{' || b == '}' || b == '[' || b == ']' ||
        b == '|' || b == '=' || b == '<' || b == '>' || b == '&') {
      markup_delims++;
    }

    /* Fast structural token probes matching MCS1 wiki/XML signals */
    if (b == '<') {
      if (starts_with(buf, n, i, "<page>", 6) ||
          starts_with(buf, n, i, "<text", 5) ||
          starts_with(buf, n, i, "<revision>", 10) ||
          starts_with(buf, n, i, "<title>", 7) ||
          starts_with(buf, n, i, "<ref", 4)) {
        xml_wiki_tokens++;
      }
    } else if (b == '[' && i + 1 < n && buf[i + 1] == '[') {
      xml_wiki_tokens++;
    } else if (b == '{' && i + 1 < n && buf[i + 1] == '{') {
      xml_wiki_tokens++;
    } else if (b == '&' && (starts_with(buf, n, i, "&quot;", 6) ||
                            starts_with(buf, n, i, "&lt;", 4) ||
                            starts_with(buf, n, i, "&gt;", 4))) {
      xml_wiki_tokens++;
    } else if (b == 'h' && (starts_with(buf, n, i, "http://", 7) ||
                            starts_with(buf, n, i, "https://", 8))) {
      xml_wiki_tokens++;
    }

    /* Word-density proxy matching [A-Za-z][A-Za-z_]{4,31} (len >= 5) */
    if (!in_word) {
      if (is_alpha(b)) {
        in_word = 1;
        word_run = 1;
      }
    } else {
      if (is_word_char(b) && word_run < 32) {
        word_run++;
      } else {
        if (word_run >= 5) {
          word_tokens++;
        }
        if (is_alpha(b)) {
          in_word = 1;
          word_run = 1;
        } else {
          in_word = 0;
          word_run = 0;
        }
      }
    }

    /* Verified 4-byte and 8-byte repeat lookback proxies (endian-independent LE assembly) */
    if (i + 4 <= n) {
      uint32_t v = (uint32_t)buf[i] |
                   ((uint32_t)buf[i + 1] << 8) |
                   ((uint32_t)buf[i + 2] << 16) |
                   ((uint32_t)buf[i + 3] << 24);
      uint32_t h = (v * 2654435761U) >> 16;
      uint32_t prev = pos4[h];
      if (prev > 0) {
        size_t prev_idx = (size_t)(prev - 1U);
        size_t dist = i - prev_idx;
        if (dist <= 524288U && memcmp(buf + prev_idx, buf + i, 4) == 0) {
          hit4_512k++;
          if (dist <= 65536U) {
            hit4_64k++;
            if (i + 8 <= n && memcmp(buf + prev_idx, buf + i, 8) == 0) {
              hit8_64k++;
            }
          }
          if (dist <= 4096U) {
            hit4_4k++;
          }
        }
      }
      pos4[h] = (uint32_t)(i + 1U);
    }
  }
  if (in_word && word_run >= 5) {
    word_tokens++;
  }

  double dn = (double)n;
  double h1 = 0.0;
  uint32_t uniq = 0;
  for (int c = 0; c < 256; c++) {
    if (uni[c] > 0) {
      uniq++;
      double p = (double)uni[c] / dn;
      h1 -= p * log2(p);
    }
  }

  double h2 = 0.0;
  if (n > 1) {
    double bi_bits = 0.0;
    for (int p = 0; p < 256; p++) {
      uint32_t row = prev_totals[p];
      if (row == 0) {
        continue;
      }
      double drow = (double)row;
      size_t base = (size_t)p << 8;
      for (int c = 0; c < 256; c++) {
        uint32_t cnt = bi[base | (size_t)c];
        if (cnt > 0) {
          double dc = (double)cnt;
          bi_bits += dc * log2(drow / dc);
        }
      }
    }
    h2 = bi_bits / (double)(n - 1);
  }

  free(bi);
  free(pos4);

  double kb = dn / 1024.0;
  double pos4_denom = (n >= 4) ? (double)(n - 3) : 1.0;
  double pos8_denom = (n >= 8) ? (double)(n - 7) : 1.0;

  out->h1_bpb = h1;
  out->h2_bpb = h2;
  out->unique_bytes_ratio = (double)uniq / 256.0;
  out->ascii_printable_ratio = (double)ascii_printable / dn;
  out->utf8_multibyte_ratio = (double)utf8_multi / dn;
  out->whitespace_ratio = (double)whitespace / dn;
  out->digit_ratio = (double)digits / dn;
  out->upper_ratio = (double)uppers / dn;
  out->newline_ratio = (double)newlines / dn;
  out->zero_byte_ratio = (double)zeros / dn;
  out->run_len_ratio = (n > 1) ? ((double)run_eq / (double)(n - 1)) : 0.0;
  out->markup_delim_ratio = (double)markup_delims / dn;
  out->xml_wiki_token_per_kb = (kb > 0.0) ? ((double)xml_wiki_tokens / kb) : 0.0;
  out->word_token_per_kb = (kb > 0.0) ? ((double)word_tokens / kb) : 0.0;
  out->repeat_4b_4k = (double)hit4_4k / pos4_denom;
  out->repeat_4b_64k = (double)hit4_64k / pos4_denom;
  out->repeat_4b_512k = (double)hit4_512k / pos4_denom;
  out->repeat_8b_64k = (double)hit8_64k / pos8_denom;

  out->extract_wall_ns = now_ns(CLOCK_MONOTONIC) - wall0;
  out->extract_cpu_ns = now_ns(CLOCK_PROCESS_CPUTIME_ID) - cpu0;
  return 0;
}

static void print_json(const BlockFeatures *f) {
  printf(
      "{\"block_bytes\":%zu,"
      "\"h1_bpb\":%.8f,"
      "\"h2_bpb\":%.8f,"
      "\"unique_bytes_ratio\":%.8f,"
      "\"ascii_printable_ratio\":%.8f,"
      "\"utf8_multibyte_ratio\":%.8f,"
      "\"whitespace_ratio\":%.8f,"
      "\"digit_ratio\":%.8f,"
      "\"upper_ratio\":%.8f,"
      "\"newline_ratio\":%.8f,"
      "\"zero_byte_ratio\":%.8f,"
      "\"run_len_ratio\":%.8f,"
      "\"markup_delim_ratio\":%.8f,"
      "\"xml_wiki_token_per_kb\":%.8f,"
      "\"word_token_per_kb\":%.8f,"
      "\"repeat_4b_4k\":%.8f,"
      "\"repeat_4b_64k\":%.8f,"
      "\"repeat_4b_512k\":%.8f,"
      "\"repeat_8b_64k\":%.8f,"
      "\"extract_wall_ns\":%llu,"
      "\"extract_cpu_ns\":%llu}\n",
      f->block_bytes,
      f->h1_bpb,
      f->h2_bpb,
      f->unique_bytes_ratio,
      f->ascii_printable_ratio,
      f->utf8_multibyte_ratio,
      f->whitespace_ratio,
      f->digit_ratio,
      f->upper_ratio,
      f->newline_ratio,
      f->zero_byte_ratio,
      f->run_len_ratio,
      f->markup_delim_ratio,
      f->xml_wiki_token_per_kb,
      f->word_token_per_kb,
      f->repeat_4b_4k,
      f->repeat_4b_64k,
      f->repeat_4b_512k,
      f->repeat_8b_64k,
      (unsigned long long)f->extract_wall_ns,
      (unsigned long long)f->extract_cpu_ns);
}

static int read_all_stdin(uint8_t **out_buf, size_t *out_len) {
  size_t cap = 65536U;
  size_t len = 0U;
  uint8_t *buf = (uint8_t *)malloc(cap);
  if (!buf) {
    return -1;
  }
  for (;;) {
    if (len == cap) {
      size_t next_cap = cap * 2U;
      uint8_t *next = (uint8_t *)realloc(buf, next_cap);
      if (!next) {
        free(buf);
        return -1;
      }
      buf = next;
      cap = next_cap;
    }
    size_t got = fread(buf + len, 1, cap - len, stdin);
    len += got;
    if (got == 0) {
      if (ferror(stdin)) {
        free(buf);
        return -1;
      }
      break;
    }
  }
  *out_buf = buf;
  *out_len = len;
  return 0;
}

static int process_file_slice(const char *path, uint64_t offset, uint64_t length) {
  FILE *fp = fopen(path, "rb");
  if (!fp) {
    fprintf(stderr, "open failed (%s): %s\n", path, strerror(errno));
    return 1;
  }
  if (fseeko(fp, (off_t)offset, SEEK_SET) != 0) {
    fprintf(stderr, "seek failed (%s @ %llu)\n", path, (unsigned long long)offset);
    fclose(fp);
    return 1;
  }
  uint8_t *buf = NULL;
  if (length > 0) {
    buf = (uint8_t *)malloc((size_t)length);
    if (!buf) {
      fprintf(stderr, "oom allocating %llu bytes\n", (unsigned long long)length);
      fclose(fp);
      return 1;
    }
    size_t got = fread(buf, 1, (size_t)length, fp);
    if (got != (size_t)length) {
      fprintf(stderr, "short read (%s): got %zu expected %llu\n",
              path, got, (unsigned long long)length);
      free(buf);
      fclose(fp);
      return 1;
    }
  }
  fclose(fp);

  BlockFeatures feat;
  if (compute_features(buf, (size_t)length, &feat) != 0) {
    free(buf);
    fprintf(stderr, "compute_features failed\n");
    return 1;
  }
  free(buf);
  print_json(&feat);
  return 0;
}

static int run_batch(void) {
  char line[4096];
  while (fgets(line, sizeof(line), stdin) != NULL) {
    size_t n = strlen(line);
    while (n > 0 && (line[n - 1] == '\n' || line[n - 1] == '\r')) {
      line[--n] = '\0';
    }
    if (n == 0) {
      continue;
    }
    char *t1 = strchr(line, '\t');
    if (!t1) {
      fprintf(stderr, "bad batch line (missing tab 1)\n");
      return 1;
    }
    *t1 = '\0';
    char *t2 = strchr(t1 + 1, '\t');
    if (!t2) {
      fprintf(stderr, "bad batch line (missing tab 2)\n");
      return 1;
    }
    *t2 = '\0';
    char *end1 = NULL;
    char *end2 = NULL;
    unsigned long long offset = strtoull(line, &end1, 10);
    unsigned long long length = strtoull(t1 + 1, &end2, 10);
    if (!end1 || *end1 != '\0' || !end2 || *end2 != '\0') {
      fprintf(stderr, "bad batch offset/length\n");
      return 1;
    }
    const char *path = t2 + 1;
    if (process_file_slice(path, (uint64_t)offset, (uint64_t)length) != 0) {
      return 1;
    }
  }
  return 0;
}

int main(int argc, char **argv) {
  if (argc == 2 && strcmp(argv[1], "--stdin") == 0) {
    uint8_t *buf = NULL;
    size_t len = 0;
    if (read_all_stdin(&buf, &len) != 0) {
      fprintf(stderr, "failed reading stdin\n");
      return 1;
    }
    BlockFeatures feat;
    int rc = compute_features(buf, len, &feat);
    free(buf);
    if (rc != 0) {
      fprintf(stderr, "compute_features failed\n");
      return 1;
    }
    print_json(&feat);
    return 0;
  }

  if (argc == 2 && strcmp(argv[1], "--batch-measured") == 0) {
    int status = run_batch();
    if (status != 0) return status;
    struct rusage usage;
    if (fflush(stdout) != 0 || getrusage(RUSAGE_SELF, &usage) != 0) return 1;
    unsigned long long peak = (unsigned long long)usage.ru_maxrss;
#ifndef __APPLE__
    peak *= 1024ULL;
#endif
    fprintf(stderr, "{\"cpu_ns\":%llu,\"rss_bytes\":%llu}\n",
            (unsigned long long)now_ns(CLOCK_PROCESS_CPUTIME_ID), peak);
    return 0;
  }

  if (argc == 2 && strcmp(argv[1], "--batch") == 0) {
    return run_batch();
  }

  if (argc == 7 &&
      strcmp(argv[1], "--file") == 0 &&
      strcmp(argv[3], "--offset") == 0 &&
      strcmp(argv[5], "--length") == 0) {
    char *end1 = NULL;
    char *end2 = NULL;
    unsigned long long offset = strtoull(argv[4], &end1, 10);
    unsigned long long length = strtoull(argv[6], &end2, 10);
    if (!end1 || *end1 != '\0' || !end2 || *end2 != '\0') {
      fprintf(stderr, "invalid offset/length\n");
      return 1;
    }
    return process_file_slice(argv[2], (uint64_t)offset, (uint64_t)length);
  }

  fprintf(stderr,
          "usage:\n"
          "  %s --stdin\n"
          "  %s --file <path> --offset <u64> --length <u64>\n"
          "  %s --batch   (tab-separated: offset\\tlength\\tpath per line)\n",
          argv[0], argv[0], argv[0]);
  return 2;
}
