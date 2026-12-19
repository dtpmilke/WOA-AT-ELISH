// SPDX-License-Identifier: MIT
#include <pthread.h>
#include <time.h>
#include <stdio.h>
int main(void) {
  pthread_condattr_t attr;
  pthread_cond_t cv;
  if (pthread_condattr_init(&attr)) return 1;
  int old = pthread_condattr_setclock(&attr, CLOCK_MONOTONIC);
  printf("old setclock=%d\n", old);
  if (pthread_condattr_destroy(&attr)) return 2;
  if (pthread_condattr_init(&attr)) return 3;
  if (pthread_cond_init(&cv,&attr)) return 4;
  if (pthread_condattr_destroy(&attr)) return 5;
  if (pthread_cond_broadcast(&cv)) return 6;
  if (pthread_cond_destroy(&cv)) return 7;
  puts("default init+broadcast+destroy OK");
  return 0;
}
