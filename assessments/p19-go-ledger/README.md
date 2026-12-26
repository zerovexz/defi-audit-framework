# Local Go module assignment controls

This approved source-only module has two packages. The clean control returns the value of its initial arithmetic assignment. The seeded control deliberately replaces the initial value before reading it so that the reviewed SA4006 rule has a positive observation. These small routines are for analysis only. The runner executes Staticcheck with the checked Go toolchain and does not execute package code.
