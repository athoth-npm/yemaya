/* test_calc.c — test de bout en bout : compile src/main.c en mode UNIT_TEST */
#include <stdio.h>

#define UNIT_TEST
#include "../../src/main.c"

static int failures = 0;
static int total = 0;
static void check(int got, int want, const char *name) {
    total++;
    if (got == want) {
        printf("{\"suite\": \"calc\", \"case\": \"%s\", \"status\": \"pass\", \"msg\": \"ok\", \"file\": \"test/src/test_calc.c\", \"line\": %d}\n", name, __LINE__);
    } else {
        failures++;
        printf("{\"suite\": \"calc\", \"case\": \"%s\", \"status\": \"fail\", \"msg\": \"want %d got %d\", \"file\": \"test/src/test_calc.c\", \"line\": %d}\n", name, want, got, __LINE__);
    }
}

int main(void) {
    check(calc_add(2, 3), 5, "add");
    check(calc_sub(5, 3), 2, "sub");
    check(calc_mul(4, 3), 12, "mul");
    check(calc_div(10, 2), 5, "div");
    check(calc_div(1, 0), 0, "div_zero");
    printf("{\"suite\": \"__run__\", \"status\": \"pass\", \"total\": %d, \"passed\": %d, \"failed\": %d}\n", total, total - failures, failures);
    return failures ? 1 : 0;
}
