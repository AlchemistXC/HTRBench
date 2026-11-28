function tests = test_models_and_io
tests = functiontests(localfunctions);
end

function testDefaults(testCase)
project = model.HTRProject("Example");
verifyEqual(testCase, project.schemaVersion, 1);
verifyEqual(testCase, project.roi.sizeMM, [40,40]);
verifyEqual(testCase, project.roi.ringSizesMM, [50,60,80]);
verifyEqual(testCase, model.CircuitSpec().referenceResistance(), 13.5^2/60, 'AbsTol', 1e-12);
end

function testDemoAndRoundTrip(testCase)
project = io.createDemoProject();
verifyEqual(testCase, numel(project.items), 2);
verifyGreaterThan(testCase, project.items(1).wireGraph.totalHeatingLengthMM(), 500);
verifyNotEqual(testCase, project.items(1).wireGraph.totalHeatingLengthMM(), ...
    project.items(2).wireGraph.totalHeatingLengthMM());
folder = tempname;
mkdir(folder);
cleanup = onCleanup(@() rmdir(folder,'s'));
path = fullfile(folder, 'demo.mat');
io.saveProject(project, path);
loaded = io.loadProject(path);
verifyEqual(testCase, numel(loaded.items), 2);
verifyEqual(testCase, loaded.items(1).wireGraph.totalHeatingLengthMM(), ...
    project.items(1).wireGraph.totalHeatingLengthMM(), 'AbsTol', 1e-9);
verifyEqual(testCase,loaded.items(1).carrierSizeMM,[150,150]);
verifyEqual(testCase,loaded.items(1).carrierMask, ...
    project.items(1).carrierMask);
end

function testCSVImport(testCase)
folder = tempname;
mkdir(folder);
cleanup = onCleanup(@() rmdir(folder,'s'));
path = fullfile(folder, 'logger.csv');
source = table([0;1;2],[13;13;13],[4;4;3.5], ...
    'VariableNames', {'Time_s','Voltage_V','Current_A'});
writetable(source,path);
thermal = io.importLoggerCSV(path);
verifyEqual(testCase, thermal.t_s, [0;1;2]);
verifyEqual(testCase, thermal.I_A, [4;4;3.5]);
end

function testChineseCSVAndTrainingPatches(testCase)
folder = tempname;
mkdir(folder);
cleanup = onCleanup(@()rmdir(folder,'s'));
source = table([0;1;2],[13;13;13],[4;4;3.5], ...
    'VariableNames',{'时间','电压','电流'});
path = fullfile(folder,'logger_cn.csv');
writetable(source,path);
thermal = io.importLoggerCSV(path);
verifyEqual(testCase,thermal.t_s,[0;1;2]);
verifyEqual(testCase,thermal.I_A,[4;4;3.5]);
project = io.createDemoProject();
patchFolder = fullfile(folder,'patches');
count = io.exportTrainingPatch(project.items(1),patchFolder);
verifyEqual(testCase,count,4);
patchMask = imread(fullfile(patchFolder,'mask_0001.png'));
verifySize(testCase,patchMask,[512,512]);
verifyTrue(testCase,all(ismember(unique(patchMask(:)),uint8([0;255]))));
end

function testJapaneseUnitsAndManualColumnMapping(testCase)
source = table([0;1000;2000],[13500;13500;13400], ...
    [4000;3900;3800],[293.15;294.15;295.15], ...
    'VariableNames',{'時間_ms','電圧_mV','電流_mA','銅板温度_K'});
mapping = io.suggestLoggerColumns(source);
verifyEqual(testCase,mapping.time,"時間_ms");
verifyEqual(testCase,mapping.units.time,"ms");
verifyEqual(testCase,mapping.units.voltage,"mV");
verifyEqual(testCase,mapping.units.current,"mA");
verifyEqual(testCase,mapping.units.copperTemp,"K");
thermal = io.importLoggerCSV(source);
verifyEqual(testCase,thermal.t_s,[0;1;2]);
verifyEqual(testCase,thermal.V_V,[13.5;13.5;13.4]);
verifyEqual(testCase,thermal.I_A,[4;3.9;3.8]);
verifyEqual(testCase,thermal.T_cu_C,[20;21;22],'AbsTol',1e-10);
path = [tempname,'.csv'];
cleanup = onCleanup(@()deleteIfPresent(path));
writetable(source,path,'Encoding','Shift_JIS');
shiftJis = io.importLoggerCSV(path);
verifyEqual(testCase,shiftJis.t_s,[0;1;2]);
verifyEqual(testCase,shiftJis.T_cu_C,[20;21;22],'AbsTol',1e-10);
unknown = table([0;500;1000],[12;12;12],[2;2;2], ...
    'VariableNames',{'Clock','U','J'});
override = struct('time',"Clock",'voltage',"U",'current',"J", ...
    'units',struct('time',"ms",'voltage',"V",'current',"A"));
manual = io.importLoggerCSV(unknown,override);
verifyEqual(testCase,manual.t_s,[0;0.5;1]);
verifyEqual(testCase,manual.I_A,[2;2;2]);
end

function deleteIfPresent(path)
if isfile(path), delete(path); end
end
