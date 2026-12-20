# Masukan: dok/dat/benchmark_100_vektor.dat
# Kolom: 1 no 2 skor_fpc 3 skor_qpc 4 skor_qesp 5 diff_fpc_qesp 6 setuju_fpc_qesp
load "dok/gnuplot/umum.gp"
set output "dok/gbr/benchmark_100_vektor.pdf"

set xlabel "Indeks vektor acuan ke- (1..100)"
set ylabel "Galat mutlak skor |F-PC - Q-ESP|"
set yrange [0:0.022]
set style data linespoints

plot "dok/dat/benchmark_100_vektor.dat" using 1:5 ls 1 title "|Skor F-PC - Q-ESP|", \
     0.020 ls 9 with lines title "Ambang batas kontrak (0,020)"
