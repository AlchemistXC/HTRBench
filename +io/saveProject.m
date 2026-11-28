function saveProject(project, filePath)
%SAVEPROJECT Persist a validated, versioned HTR project.
if ~isa(project, 'model.HTRProject')
    error('HTRBench:InvalidProject', 'Expected model.HTRProject.');
end
project.validate();
if any(arrayfun(@(item) item.wireGraphDirty,project.items))
    error('HTRBench:StaleTopology', ...
        'Rebuild edited wire topology before saving the project.');
end
filePath = char(string(filePath));
if isempty(filePath)
    error('HTRBench:InvalidPath', 'Project path cannot be empty.');
end
[folder,~,extension] = fileparts(filePath);
if ~strcmpi(extension, '.mat')
    error('HTRBench:InvalidPath', 'Project files must use the .mat extension.');
end
if ~isempty(folder) && ~isfolder(folder)
    mkdir(folder);
end
save(filePath, 'project', '-mat');
end
