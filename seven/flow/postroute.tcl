# Independent readback of the routed database with extracted interconnect.
set results $::env(CPU117_RESULTS)
set reports $::env(CPU117_REPORTS)
set cells $::env(CPU117_LIB)
read_liberty $cells
read_db $results/6_final.odb
read_sdc $results/6_final.sdc
read_spef $results/6_final.spef
set_propagated_clock [all_clocks]
if {![design_is_routed]} { error "Unrouted nets" }
check_setup -verbose > $reports/constraints.rpt
if {[file size $reports/constraints.rpt] > 0} { error "Review constraints.rpt" }
report_parasitic_annotation -report_unannotated > $reports/parasitics.rpt
set block [ord::get_db_block]
set idle [open $reports/unloaded.rpt w]
foreach inst [$block getInsts] {
    foreach pin [$inst getITerms] {
        if {[$pin getIoType] ne "OUTPUT" || [$pin getSigType] ni {SIGNAL CLOCK}} { continue }
        set net [$pin getNet]
        if {$net eq "NULL" || ( [llength [$net getITerms]] == 1 && ![llength [$net getBTerms]] )} {
            puts $idle " [$inst getName]/[[$pin getMTerm] getName]"
        }
    }
}
close $idle
report_worst_slack -max -digits 6
report_worst_slack -min -digits 6
report_tns -max -digits 6
report_tns -min -digits 6
report_clock_skew -setup -digits 6 > $reports/skew_setup.rpt
report_clock_skew -hold -digits 6 > $reports/skew_hold.rpt
foreach {type name} {max setup min hold} {
    report_checks -path_delay $type -group_path_count 10 -format full_clock_expanded \
        -fields {slew capacitance fanout input_pin} -digits 5 > $reports/$name.rpt
    report_checks -path_delay $type -group_path_count 10 -format json > $reports/$name.json
}
report_checks -from [get_ports dm_rdata*] -path_delay max -digits 5 > $reports/load.rpt
report_checks -from [get_ports im_data*] -path_delay max -digits 5 > $reports/fetch.rpt
report_checks -from [all_registers -output_pins] -to [all_registers -data_pins] \
    -path_delay max -digits 5 > $reports/reg_to_reg.rpt
write_sdf -no_timestamp -digits 5 $results/6_final.sdf
read_vcd -scope tb_seven/board/U_Core $::env(CPU117_ROOT)/build/contest.vcd
report_activity_annotation -report_unannotated > $reports/activity.rpt
report_power -digits 7 > $reports/power.rpt
report_power -digits 9 -format json > $reports/power.json
foreach {net voltage} {VDD 1.8 VSS 0.0} {
    check_power_grid -net $net
    set_pdnsim_net_voltage -net $net -voltage $voltage
    analyze_power_grid -net $net -voltage_file $reports/$net.csv
}
puts "CPU117 postroute complete"
