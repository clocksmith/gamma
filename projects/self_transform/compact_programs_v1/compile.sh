#!/bin/sh
set -eu
cc -O3 -std=c11 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -Werror -fPIC -shared engine.c -o engine.so
