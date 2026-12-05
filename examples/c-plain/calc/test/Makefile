# ==============================================================================
# Makefile de test de calc (projet C generique : Makefile propre, pas de maitre)
# ==============================================================================

CC ?= gcc
CFLAGS ?= -Wall -Wextra

test_calc: src/test_calc.c
	$(CC) $(CFLAGS) -o $@ $<

.PHONY: test clean
test: test_calc

clean:
	rm -f test_calc
