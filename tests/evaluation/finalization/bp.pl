% Single JSON request/response per line. Keep failure attached to its request.
:- use_module(library(http/json)).
start :-
    current_prolog_flag(argv, [Host, Source|_]),
    ensure_loaded(Host), assertz(working_dir('.')),
    read_file_to_string(Source, Code, []), process_metta_string(Code, _),
    writeln(ready), flush_output,
    repeat, read_line_to_string(user_input, Line),
    ( Line == end_of_file -> !
    ; atom_json_dict(Line, J, [value_string_as(atom)]),
      ( once(request(J, R)) -> Answer=R ; Answer=[] ),
      json_write(current_output, Answer, [width(0)]), nl, flush_output, fail
    ).

request(J, F) :- J.op==compile, !, 'STV.compile'(J.kb,J.mode,F).
request(J, R) :- 'BP.run'(J.fs,J.limit,J.tol,J.rate,R).
