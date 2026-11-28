function data = readLoggerTable(filePath,encoding)
%READLOGGERTABLE Read a CSV while retaining its original column headings.
filePath = char(string(filePath));
if ~isfile(filePath)
    error('HTRBench:MissingLogger','Logger CSV does not exist.');
end
if nargin < 2 || isempty(encoding), encoding = "UTF-8"; end
if string(encoding) == "auto"
    try
        data = readtable(filePath,'VariableNamingRule','preserve', ...
            'Encoding','UTF-8');
        names = string(data.Properties.VariableNames);
        if any(contains(names,char(65533)))
            data = readtable(filePath,'VariableNamingRule','preserve', ...
                'Encoding','Shift_JIS');
        end
    catch
        data = readtable(filePath,'VariableNamingRule','preserve', ...
            'Encoding','Shift_JIS');
    end
else
    data = readtable(filePath,'VariableNamingRule','preserve', ...
        'Encoding',char(string(encoding)));
end
if height(data) < 2
    error('HTRBench:InvalidLogger','Logger CSV needs at least two rows.');
end
end
