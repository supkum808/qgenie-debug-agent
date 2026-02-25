CC ?= gcc
CFLAGS ?= -O0 -g -Wall -Wextra -Werror

all: app

app: src/main.c
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -f app
