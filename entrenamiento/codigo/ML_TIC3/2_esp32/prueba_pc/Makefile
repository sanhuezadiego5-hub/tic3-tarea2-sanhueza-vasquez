CC ?= gcc
ENGINE = ../../../inferencia/b2
CFLAGS = -std=c99 -O3 -Wall -Wextra -Wpedantic -Werror=double-promotion -Werror=float-conversion -ffp-contract=off
prueba_pc: prueba_pc.c $(ENGINE)/b2_engine.c $(ENGINE)/b2_engine.h
	$(CC) $(CFLAGS) -I$(ENGINE) prueba_pc.c $(ENGINE)/b2_engine.c -lm -o $@
clean:
	rm -f prueba_pc
