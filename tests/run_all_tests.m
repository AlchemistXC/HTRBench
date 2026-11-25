%RUN_ALL_TESTS Execute the available HTRBench function-based tests.
root = fileparts(fileparts(mfilename('fullpath')));
addpath(root);
results = runtests(fullfile(root, 'tests'), 'IncludeSubfolders', false);
disp(results);
assert(~isempty(results) && all([results.Passed]), ...
    'HTRBench:TestsFailed', 'One or more HTRBench tests failed.');
