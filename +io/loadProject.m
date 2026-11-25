function project = loadProject(filePath)
%LOADPROJECT Load and validate a saved HTR project.
filePath = char(string(filePath));
if ~isfile(filePath)
    error('HTRBench:MissingProject', 'Project file does not exist: %s', filePath);
end
data = load(filePath, 'project');
if ~isfield(data, 'project') || ~isa(data.project, 'model.HTRProject')
    error('HTRBench:InvalidProject', 'MAT file contains no HTR project.');
end
project = data.project;
project.validate();
end
