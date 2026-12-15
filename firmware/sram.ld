ENTRY(entry)
MEMORY { ram (rwx) : ORIGIN = 0x080e0000, LENGTH = 32K }
SECTIONS {
  .text : { *(.entry) *(.text*) *(.rodata*) } > ram
  ASSERT(SIZEOF(.text) <= 4096, "Code overlaps radar configuration")
  .data : { *(.data*) *(.bss*) } > ram
  ASSERT(SIZEOF(.data) == 0, "No runtime data initialization")
}
