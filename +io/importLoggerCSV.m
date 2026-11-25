function thermal = importLoggerCSV(filePath)
%IMPORTLOGGERCSV Read common English and Chinese logger column headers.
filePath = char(string(filePath));
if ~isfile(filePath)
    error('HTRBench:MissingLogger', 'Logger CSV does not exist.');
end
data = readtable(filePath, 'VariableNamingRule', 'preserve');
if height(data) < 2
    error('HTRBench:InvalidLogger', 'Logger CSV needs at least two rows.');
end
timeValues = pickColumn(data, ["t","times","time","elapsedtimes","seconds","时间","时间秒"]);
if isempty(timeValues)
    error('HTRBench:InvalidLogger', 'Logger CSV needs a time column in seconds.');
end
if isdatetime(timeValues)
    timeValues = seconds(timeValues - timeValues(1));
elseif isduration(timeValues)
    timeValues = seconds(timeValues);
end
if ~isnumeric(timeValues)
    error('HTRBench:InvalidLogger', 'Time values must be numeric, datetime or duration.');
end
voltage = pickColumn(data, ["v","vv","voltage","voltagev","电压","电压v"]);
current = pickColumn(data, ["i","ia","current","currenta","电流","电流a"]);
wireTemp = pickColumn(data, ["twire","twirec","wiretemp","wiretemperature","线温","发热丝温度"]);
copperTemp = pickColumn(data, ["tcu","tcuc","coppertemp","coppertemperature","铜板温度"]);
ambientTemp = pickColumn(data, ["tamb","tambc","ambienttemp","环境温度"]);
if isempty(voltage) || (isempty(current) && isempty(wireTemp))
    error('HTRBench:InvalidLogger', 'Logger needs voltage and current or wire temperature.');
end
if isempty(ambientTemp), ambientTemp = 20; end
thermal = model.ThermalData('t_s', double(timeValues(:)), ...
    'V_V', asNumeric(voltage), 'I_A', asNumeric(current), ...
    'T_wire_C', asNumeric(wireTemp), 'T_cu_C', asNumeric(copperTemp), ...
    'T_amb_C', asNumeric(ambientTemp));
end

function values = pickColumn(data, aliases)
values = [];
names = string(data.Properties.VariableNames);
cleanNames = strings(size(names));
for k = 1:numel(names)
    cleanNames(k) = lower(regexprep(names(k), '[^a-zA-Z0-9一-龥]', ''));
end
for k = 1:numel(aliases)
    hit = find(cleanNames == lower(aliases(k)), 1);
    if ~isempty(hit)
        values = data.(char(names(hit)));
        return;
    end
end
end

function values = asNumeric(values)
if isempty(values), return; end
if iscellstr(values) || isstring(values)
    values = str2double(string(values));
end
if ~isnumeric(values) || any(~isfinite(values(:)))
    error('HTRBench:InvalidLogger', 'Logger columns must contain finite numbers.');
end
values = double(values(:));
end
