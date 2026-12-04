# ==============================================================================
# Makefile du module de test calc (pattern Make/doc/test)
# Le prereq ../debug/bin/calc.so porte TARGET_DEPS -> -L../debug/bin -lcalc64 ;
# le prereq ../include/calc_ops.h porte -I../include (header public genere).
# ==============================================================================

.PHONY: test clean ../debug/bin/calc.so ../include/calc_ops.h

test: ../debug/bin/calc.so ../include/calc_ops.h
	$(MAKE_CMD) test_calc "SRC=test_calc.c"

clean:
	$(MAKE_CMD) clean
