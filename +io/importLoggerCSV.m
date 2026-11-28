function thermal = importLoggerCSV(source,override)
%IMPORTLOGGERCSV Map logger columns and convert measured values to SI units.
if istable(source)
    data = source;
else
    data = io.readLoggerTable(source,"auto");
end
if height(data) < 2
    error('HTRBench:InvalidLogger','Logger CSV needs at least two rows.');
end
mapping = io.suggestLoggerColumns(data);
if nargin >= 2 && ~isempty(override)
    fields = {'time','voltage','current','wireTemp', ...
        'copperTemp','ambientTemp'};
    for k = 1:numel(fields)
        if isfield(override,fields{k})
            mapping.(fields{k}) = override.(fields{k});
        end
    end
    if isfield(override,'units')
        units = fieldnames(override.units);
        for k = 1:numel(units)
            mapping.units.(units{k}) = override.units.(units{k});
        end
    end
end
timeValues = selectedColumn(data,mapping.time);
if isempty(timeValues)
    error('HTRBench:InvalidLogger','Select a time column.');
end
if isdatetime(timeValues)
    timeValues = seconds(timeValues-timeValues(1));
elseif isduration(timeValues)
    timeValues = seconds(timeValues);
else
    timeValues = numericColumn(timeValues);
    switch string(mapping.units.time)
        case "s"
        case "ms"
            timeValues = timeValues/1000;
        otherwise
            error('HTRBench:InvalidLogger','Time unit must be s or ms.');
    end
end
voltage = convertColumn(data,mapping.voltage,mapping.units.voltage, ...
    "voltage");
current = convertColumn(data,mapping.current,mapping.units.current, ...
    "current");
wireTemp = convertColumn(data,mapping.wireTemp,mapping.units.wireTemp, ...
    "temperature");
copperTemp = convertColumn(data,mapping.copperTemp, ...
    mapping.units.copperTemp,"temperature");
ambientTemp = convertColumn(data,mapping.ambientTemp, ...
    mapping.units.ambientTemp,"temperature");
if isempty(voltage) || (isempty(current) && isempty(wireTemp))
    error('HTRBench:InvalidLogger', ...
        'Logger needs voltage and current or wire temperature.');
end
if isempty(ambientTemp), ambientTemp = 20; end
thermal = model.ThermalData('t_s',double(timeValues(:)), ...
    'V_V',voltage,'I_A',current,'T_wire_C',wireTemp, ...
    'T_cu_C',copperTemp,'T_amb_C',ambientTemp);
end

function values = selectedColumn(data,selection)
values = [];
if isempty(selection) || strlength(string(selection)) == 0
    return;
end
if isnumeric(selection)
    validateattributes(selection,{'numeric'}, ...
        {'scalar','integer','>=',1,'<=',width(data)});
    index = selection;
else
    index = find(string(data.Properties.VariableNames) == ...
        string(selection),1);
    if isempty(index)
        error('HTRBench:InvalidLogger', ...
            'Mapped CSV column was not found: %s',char(string(selection)));
    end
end
values = data.(char(data.Properties.VariableNames{index}));
end

function values = numericColumn(values)
if isempty(values), return; end
if iscellstr(values) || isstring(values) || iscell(values)
    values = str2double(string(values));
end
if ~isnumeric(values) || any(~isfinite(values(:)))
    error('HTRBench:InvalidLogger', ...
        'Mapped logger columns must contain finite numeric values.');
end
values = double(values(:));
end

function values = convertColumn(data,selection,unit,kind)
values = selectedColumn(data,selection);
if isempty(values), return; end
values = numericColumn(values);
switch kind
    case "voltage"
        switch string(unit)
            case "V"
            case "mV", values = values/1000;
            otherwise
                error('HTRBench:InvalidLogger','Voltage unit must be V or mV.');
        end
    case "current"
        switch string(unit)
            case "A"
            case "mA", values = values/1000;
            otherwise
                error('HTRBench:InvalidLogger','Current unit must be A or mA.');
        end
    otherwise
        switch string(unit)
            case "C"
            case "K", values = values-273.15;
            otherwise
                error('HTRBench:InvalidLogger', ...
                    'Temperature unit must be C or K.');
        end
end
end
