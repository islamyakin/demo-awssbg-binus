/* Dua baris ini harus jalan sebelum paint pertama, jadi dimuat sinkron di head.
   Kata di hero menunggu motion.js (m-enter), dan moment menunggu guard mo-js. Lihat assets/starter.html di kit. */
document.documentElement.classList.add('m-enter');
setTimeout(() => document.documentElement.classList.add('m-enter-done'), 700);
document.documentElement.classList.add('mo-js');
setTimeout(() => document.documentElement.classList.add('mo-safe'), 2500);
