function! DevTermPrint() abort
  call system('lp -d devterm_printer -o cpi=12 -o lpi=6', @")
  if v:shell_error | echoerr 'Print failed' | endif
endfunction
xnoremap <leader>p y:<C-U>call DevTermPrint()<CR>
