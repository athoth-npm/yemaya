# ==============================================================================
# Makefile du module calc (projet C generique : son propre Makefile, pas de maitre)
# ==============================================================================

CC ?= gcc
CFLAGS ?= -Wall -Wextra

.PHONY: calc clean

calc: src/main.c
	@mkdir -p bin
	$(CC) $(CFLAGS) -o bin/$@ $^

clean:
	rm -rf bin
