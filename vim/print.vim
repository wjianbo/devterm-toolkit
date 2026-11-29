let s:root = fnamemodify(resolve(expand('<sfile>:p')), ':h:h')

function! DevTermPrint(size) abort
  let l:saved = getreginfo('z')
  try
    silent normal! gv"zy
    let l:selection = getreg('z')
  finally
    call setreg('z', l:saved)
  endtry
  if a:size == 0
    let l:cmd = 'sh ' . shellescape(s:root . '/scripts/print-text.sh')
  elseif a:size == -1
    let l:cmd = 'sh ' . shellescape(s:root . '/scripts/print-markdown.sh')
  else
    let l:cmd = 'env -u OUTPUT_PNG FONT_SIZE=' . a:size . ' python3 ' . shellescape(s:root . '/scripts/print-pillow.py')
  endif
  let l:output = system(l:cmd, l:selection)
  if v:shell_error
    echoerr 'Print failed: ' . l:output
  else
    echo 'Print submitted: ' . substitute(l:output, '\n\+$', '', '')
  endif
endfunction

xnoremap <leader>p :<C-U>call DevTermPrint(0)<CR>
xnoremap <leader>r :<C-U>call DevTermPrint(24)<CR>
xnoremap <leader>rs :<C-U>call DevTermPrint(20)<CR>
xnoremap <leader>rl :<C-U>call DevTermPrint(32)<CR>

xnoremap <leader>m :<C-U>call DevTermPrint(-1)<CR>
