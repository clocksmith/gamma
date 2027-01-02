# SPDX-License-Identifier: MIT
# B_0 with the reversible block transform kit. Linux, GCC and binutils.
#
#   make check        every test, plain and under sanitizers, and every gate
#   make all          build/gamma_b0 and the research build/gamma_b0_trace
#   make tables       regenerate src/gamma_tables.c from tools/gen_tables.c
#   make check-kit    the kit's own preflight and trace packer on this build (Node 22)
#   make check-style  Fawn's C style checker; needs FAWN_C=<fawn>/runtime/c

CC ?= cc
BUILD ?= build
KIT ?= ../../enwik9-block-search-v1/tx
NODE ?= node
PYTHON ?= python3

CFLAGS := -std=c11 -Wall -Wextra -Wpedantic -Wconversion -Werror
INCLUDE := -Iinclude -I$(KIT)/include -Itests -Itools
RELEASE := $(CFLAGS) -O2 $(INCLUDE)
RESEARCH := $(RELEASE) -DGAMMA_TRACE_RESIDUAL
SANITIZE := $(CFLAGS) -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all $(INCLUDE)
FREESTANDING := $(CFLAGS) -Os -ffreestanding -fno-builtin -fno-tree-loop-distribute-patterns \
	-fno-fast-math -fno-stack-protector -nostdlib -static $(INCLUDE)

DECODER := src/gamma_codec.c src/gamma_b0_model.c src/gamma_b0_coder.c src/gamma_tables.c \
	src/gamma_sha256.c $(KIT)/src/gamma_tx_chain_dec.c candidates/tx_204_dec.c
ENCODER := src/gamma_codec_enc.c $(KIT)/src/gamma_tx_chain_enc.c candidates/tx_204_enc.c
CODEC := $(DECODER) $(ENCODER)
CLI := tools/cli_support.c
HEADERS := $(wildcard include/*.h src/*.h tests/*.h tools/*.h candidates/*.h $(KIT)/include/*.h)

TESTS := test_tables test_sha256 test_b0 test_tx204 test_codec
TEST_SOURCES := tests/test_tables.c tests/test_sha256.c tests/test_b0.c tests/test_tx204.c \
	tests/test_codec.c tests/test_trace.c tests/fixture_uses_libc.c

.PHONY: all check check-tests check-sanitized check-tables check-freestanding check-release \
	check-kit check-style tables clean
.DELETE_ON_ERROR:

all: $(BUILD)/gamma_b0 $(BUILD)/gamma_b0_trace

check: check-tables check-tests check-sanitized check-freestanding check-release
	@echo "check: all gates PASS"

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/gamma_b0: tools/gamma_b0_main.c $(CLI) $(CODEC) $(HEADERS) | $(BUILD)
	$(CC) $(RELEASE) tools/gamma_b0_main.c $(CLI) $(CODEC) -o $@

$(BUILD)/gamma_b0_trace: tools/gamma_b0_trace_main.c src/gamma_trace.c $(CLI) $(CODEC) $(HEADERS) | $(BUILD)
	$(CC) $(RESEARCH) tools/gamma_b0_trace_main.c src/gamma_trace.c $(CLI) $(CODEC) -o $@

$(BUILD)/gen_corpus: tools/gen_corpus.c tests/test_support.h | $(BUILD)
	$(CC) $(RELEASE) tools/gen_corpus.c -o $@

$(BUILD)/gen_tables: tools/gen_tables.c | $(BUILD)
	$(CC) $(CFLAGS) -O2 tools/gen_tables.c -o $@

$(BUILD)/%.plain: tests/%.c $(CODEC) $(HEADERS) | $(BUILD)
	$(CC) $(RELEASE) $< $(CODEC) -o $@

$(BUILD)/%.sanitized: tests/%.c $(CODEC) $(HEADERS) | $(BUILD)
	$(CC) $(SANITIZE) $< $(CODEC) -o $@

$(BUILD)/test_trace.plain: tests/test_trace.c src/gamma_trace.c $(CODEC) $(HEADERS) | $(BUILD)
	$(CC) $(RESEARCH) tests/test_trace.c src/gamma_trace.c $(CODEC) -o $@

$(BUILD)/test_trace.sanitized: tests/test_trace.c src/gamma_trace.c $(CODEC) $(HEADERS) | $(BUILD)
	$(CC) $(SANITIZE) -DGAMMA_TRACE_RESIDUAL tests/test_trace.c src/gamma_trace.c $(CODEC) -o $@

# Each test runs on its own line, so one failure stops the run.
check-tests: $(TESTS:%=$(BUILD)/%.plain) $(BUILD)/test_trace.plain
	$(BUILD)/test_tables.plain
	$(BUILD)/test_sha256.plain
	$(BUILD)/test_b0.plain
	$(BUILD)/test_tx204.plain
	$(BUILD)/test_codec.plain
	$(BUILD)/test_trace.plain

check-sanitized: $(TESTS:%=$(BUILD)/%.sanitized) $(BUILD)/test_trace.sanitized
	$(BUILD)/test_tables.sanitized
	$(BUILD)/test_sha256.sanitized
	$(BUILD)/test_b0.sanitized
	$(BUILD)/test_tx204.sanitized
	$(BUILD)/test_codec.sanitized
	$(BUILD)/test_trace.sanitized

# The committed tables are exactly what the generator prints.
check-tables: $(BUILD)/gen_tables
	$(BUILD)/gen_tables > $(BUILD)/gamma_tables.generated.c
	cmp $(BUILD)/gamma_tables.generated.c src/gamma_tables.c

tables: $(BUILD)/gen_tables
	$(BUILD)/gen_tables > src/gamma_tables.c

# Decoder and encoder link with no libc and leave no undefined symbol. The
# fixture needs memcpy, so the same link must refuse it.
check-freestanding: | $(BUILD)
	$(CC) $(FREESTANDING) -Wl,-e,gamma_codec_decode $(DECODER) -o $(BUILD)/freestanding_decoder
	test -z "$$(nm -u $(BUILD)/freestanding_decoder)"
	$(CC) $(FREESTANDING) -Wl,-e,gamma_codec_encoder_init $(CODEC) -o $(BUILD)/freestanding_encoder
	test -z "$$(nm -u $(BUILD)/freestanding_encoder)"
	! $(CC) $(FREESTANDING) -Wl,-e,gamma_fixture_entry tests/fixture_uses_libc.c \
		-o $(BUILD)/freestanding_fixture 2> $(BUILD)/freestanding_fixture.log
	grep -q memcpy $(BUILD)/freestanding_fixture.log
	@size $(BUILD)/freestanding_decoder | tail -1

# The release program carries no trace code, the research program does, and
# both write the same archive, which decodes to the input.
check-release: all $(BUILD)/gen_corpus
	! nm $(BUILD)/gamma_b0 | grep -q gamma_trace
	nm $(BUILD)/gamma_b0_trace | grep -q gamma_trace_ledger_commit
	rm -rf $(BUILD)/release && mkdir $(BUILD)/release
	$(BUILD)/gen_corpus 2097152 7 $(BUILD)/release/pages.xml
	$(BUILD)/gamma_b0 c -m 18 -w 18 -b 524288 -t 204 $(BUILD)/release/pages.xml $(BUILD)/release/pages.gmb
	$(BUILD)/gamma_b0_trace -m 18 -w 18 -b 524288 -t 204 $(BUILD)/release/pages.xml \
		$(BUILD)/release/traced.gmb $(BUILD)/release/records.bin $(BUILD)/release/coded.bin
	cmp $(BUILD)/release/pages.gmb $(BUILD)/release/traced.gmb
	$(BUILD)/gamma_b0 d $(BUILD)/release/pages.gmb $(BUILD)/release/pages.out
	cmp $(BUILD)/release/pages.xml $(BUILD)/release/pages.out
	! $(BUILD)/gamma_b0 d $(BUILD)/release/pages.gmb $(BUILD)/release/pages.out 2> /dev/null
	head -c 5000 $(BUILD)/release/pages.gmb > $(BUILD)/release/cut.gmb
	! $(BUILD)/gamma_b0 d $(BUILD)/release/cut.gmb $(BUILD)/release/cut.out 2> /dev/null
	test ! -e $(BUILD)/release/cut.out

check-kit: check-release
	$(NODE) tests/kit_check.mjs $(KIT) $(BUILD)

check-style:
	test -n "$(FAWN_C)"
	$(PYTHON) tools/check_style.py $(FAWN_C) .

clean:
	rm -rf $(BUILD)
