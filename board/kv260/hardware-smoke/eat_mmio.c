#include <stdint.h>

uint32_t eat_read(const volatile uint32_t *reg)
{
    uint32_t value = *reg;
    __asm__ volatile("dmb oshld" ::: "memory");
    return value;
}

void eat_write(volatile uint32_t *reg, uint32_t value)
{
    __asm__ volatile("dmb oshst" ::: "memory");
    *reg = value;
    __asm__ volatile("dsb oshst" ::: "memory");
}
