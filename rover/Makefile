# Builds the controller programs into build/. Needs SDL3: brew install sdl3
CXXFLAGS := -std=c++17
SDL := $(shell brew --prefix)

all: build/connect build/gamepad

build/connect: LIBS = -lcurl
build/gamepad: CXXFLAGS += -I$(SDL)/include
build/gamepad: LIBS = -L$(SDL)/lib -lSDL3 -lcurl

build/%: controller/%.cpp controller/rover.h
	@mkdir -p build
	$(CXX) $(CXXFLAGS) $< $(LIBS) -o $@

clean:
	rm -rf build

.PHONY: all clean
