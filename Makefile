IMAGE := rcd-cpu
# Run as the current user so build files are not owned by root.
RUN := docker run --rm --user $(shell id -u):$(shell id -g) -e HOME=/tmp -v "$(CURDIR)":/workspace $(IMAGE)

# Always use this repo's own environment, even if the shell points uv at another one.
export UV_PROJECT_ENVIRONMENT := $(CURDIR)/.venv

.PHONY: image test test-cpp test-python

image:
	docker build -t $(IMAGE) -f docker/cpu.Dockerfile .

test: test-cpp test-python

test-cpp:
	$(RUN) sh -c "cmake -S . -B build -G Ninja && cmake --build build && ctest --test-dir build --output-on-failure --no-tests=error"

test-python:
	uv run --locked pytest
