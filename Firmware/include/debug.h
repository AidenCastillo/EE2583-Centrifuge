#ifndef DEBUG_H
#define DEBUG_H

#ifdef DEBUG
#include <stdio.h>
#define debug(...) printf("[DEBUG] %s:%d -> %s\n", __FILE__, __LINE__, __VA_ARGS__);
#else
#define debug(...)
#endif

#endif // DEBUG_H
