/* main.c — petit programme de calcul (exemple c-plain, projet C generique) */
#include <stdio.h>

int calc_add(int a, int b) { return a + b; }
int calc_sub(int a, int b) { return a - b; }
int calc_mul(int a, int b) { return a * b; }
int calc_div(int a, int b) { return b != 0 ? a / b : 0; }

int calc_run(void)
{
    return calc_add(1, 2) + calc_sub(4, 1) + calc_mul(2, 3) + calc_div(10, 2);
}

#ifndef UNIT_TEST
int main(void)
{
    printf("calc: 1+2 + 4-1 + 2*3 + 10/2 = %d\n", calc_run());
    return 0;
}
#endif
