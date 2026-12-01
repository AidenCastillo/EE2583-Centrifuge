// Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
// Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
// Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
#ifndef DEBUG_H
#define DEBUG_H

#ifdef DEBUG
#include <stdio.h>
#define debug(...) printf("[DEBUG] %s:%d -> %s\n", __FILE__, __LINE__, __VA_ARGS__);
#else
#define debug(...)
#endif

#endif // DEBUG_H
