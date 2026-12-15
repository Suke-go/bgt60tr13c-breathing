ENTRY(entry)
MEMORY { ram (rwx) : ORIGIN = 0x080e0000, LENGTH = 32K }
SECTIONS {
  .text : { *(.entry) *(.text*) *(.rodata*) } > ram
  .data : { *(.data*) *(.bss*) } > ram
  ASSERT(SIZEOF(.data) == 0, "No runtime data initialization")
}
