% Persistent PeTTa loader. Each request forks an untouched loaded runtime.
% All scoring and inference go through the predicates compiled from MeTTa.
:- use_module(library(http/json)).
:- use_module(library(unix)).

start :-
    current_prolog_flag(argv, [Host, Arm, Source|_]),
    ensure_loaded(Host), assertz(working_dir('.')),
    ( Arm == 'Roman' ->
        load_metta_file(Source, _), 'set-backward-query-metrics'(true, _)
    ; read_file_to_string(Source, Code, []), process_metta_string(Code, _)
    ),
    writeln(ready), flush_output, serve(Arm).

serve(Arm) :-
    read_line_to_string(user_input, Path),
    ( Path == end_of_file -> true
    ; fork(Pid),
      ( Pid == child ->
        catch((batch(Path, Arm) -> Code=0 ; Code=2), E, (print_message(error,E), Code=1)), halt(Code)
      ; wait(Pid, Status), format('done ~w~n', [Status]), flush_output, serve(Arm)
      )
    ).

batch(Path, Arm) :-
    open(Path, read, In),
    string_concat(Path, ".out", OutPath), open(OutPath, write, Out),
    repeat, read_line_to_string(In, Line),
    ( Line == end_of_file -> !, close(Out), close(In)
    ; atom_json_dict(Line, J, [value_string_as(atom)]),
      get_time(T), once(solve(Arm, J, Row, U, V)), get_time(W),
      Compile is (U-T)*1000, Solve is (V-U)*1000, Extract is (W-V)*1000,
      json_write_dict(Out, Row.put(_{compile_ms:Compile,solve_ms:Solve,extract_ms:Extract}),
                      [width(0)]), nl(Out), flush_output(Out), fail
    ).

solve('PLN', J, _{raw:Answer, trace:Trace, goal:Goal}, U, V) :- !,
    Goal=J.goal, get_time(U),
    with_output_to(string(Trace), 'PLN.Query'(J.kb, Goal, J.steps, J.tasks, J.beliefs, Answer)),
    get_time(V).
solve('Roman', J, _{raw:Answers, loaded:Counts, budget:Status, metrics:Stats}, U, V) :- !,
    K=J.name, maplist(load_stmt(K), J.kb, Counts),
    get_time(U),
    findall(A, query(J.steps, K, [':',_,J.goal,_], A), Answers),
    get_time(V), 'query-run-status'(Status), 'backward-query-metrics'(Stats).
solve(Mode, J, _{raw:[State,N,Delta,P], scopes:Scopes, tables:Tables}, U, V) :-
    'STV.compile'(J.kb, Mode, Factors), get_time(U),
    'BP.run'(Factors, 150, 1.0e-9, 0.8, [_,State,N,Delta,Beliefs]), get_time(V),
    ( memberchk(['Belief',J.goal,[_,P]],Beliefs) -> true ; P=null ),
    findall(S,(member([_,Axes,_],Factors),findall(X,member([X,_],Axes),S)),Scopes),
    ( J.debug == true -> Tables=Factors ; Tables=[] ).

load_stmt(K, Statement, Count) :-
    ( Statement == closure ->
      S=[':',[no_inverse,compose],['Implication',['And',['Under',X,Y],['ClassEdge',Y,Z]],
                                  ['Under',X,Z]],['CTV',['STV',1.0,1.0],['STV',0.0,1.0]]]
    ; Statement == base ->
      S=[':',[no_inverse,direct],['Implication',['ClassEdge',X,Y],['Under',X,Y]],
         ['CTV',['STV',1.0,1.0],['STV',0.0,1.0]]]
    ; Statement=[withdraw,Name] -> 'withdraw-named-rules!'(Name, [_|_]), S=none
    ; S=Statement ),
    ( S==none -> Count=0
    ; findall(A,compileadd(K,S,A),Atoms), length(Atoms,Count), Count>0 ).
