# Isolate the clock input from the long trunk to the CTS root.
set block [ord::get_db_block]
set pin [$block findBTerm clk]
set loads [[ $pin getNet ] getITerms]
if {[llength $loads] != 1} {error "Expected a single clock tree root"}
set sink [lindex $loads 0]
set target "[[$sink getInst] getName]/[[$sink getMTerm] getName]"
lassign [$pin getFirstPinLocation] placed x y
if {!$placed} {error "Unplaced clock pin"}
set unit [expr {double([[$block getTech] getDbUnitsPerMicron])}]
set core [$block getCoreArea]
set px [expr {max([$core xMin]/$unit + 5, min($x/$unit, [$core xMax]/$unit - 5))}]
set py [expr {max([$core yMin]/$unit + 5, min($y/$unit, [$core yMax]/$unit - 5))}]
insert_buffer -buffer_cell CLKBUF_X3 -load_pins [get_pins $target] \
    -location [list $px $py] -buffer_name clock_input -net_name clock_to_root
set load [lindex [[$pin getNet] getITerms] 0]
if {![string match "clock_input*" [[$load getInst] getName]]} {error "Clock buffer not connected"}
detailed_placement -incremental
check_placement -verbose
