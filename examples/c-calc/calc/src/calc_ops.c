/* calc_ops.c — petite bibliotheque de calcul (exemple c-calc) */
#include <calc_ops.h>

int calc_add(int a, int b) { return a + b; }
int calc_sub(int a, int b) { return a - b; }
int calc_mul(int a, int b) { return a * b; }
int calc_div(int a, int b) { return b != 0 ? a / b : 0; }
