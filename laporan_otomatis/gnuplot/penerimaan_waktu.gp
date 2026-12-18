# Masukan: dat/penerimaan_per_jam.dat
# Kolom: 1 jam_idx 2 diterima 3 ditolak 4 duplikat
load "gnuplot/umum.gp"
set output "gbr/penerimaan_waktu.pdf"

set xlabel "Jendela waktu (jam ke-)"
set ylabel "Jumlah pesan"
set style data linespoints

plot "dat/penerimaan_per_jam.dat" using 1:2 ls 1 title "Diterima", \
     "" using 1:3 ls 9 title "Ditolak (surat mati)", \
     "" using 1:4 ls 2 title "Duplikat dibuang"
