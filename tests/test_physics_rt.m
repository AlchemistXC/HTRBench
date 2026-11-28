function tests = test_physics_rt
tests = functiontests(localfunctions);
end

function testResistanceModes(testCase)
circuit = model.CircuitSpec();
verifyEqual(testCase,physics.evalResistance(circuit,80),3.402,'AbsTol',1e-12);
poly = model.CircuitSpec('rtMode',"poly",'polyCoeffs',[0.002,0.00001]);
verifyEqual(testCase,physics.evalResistance(poly,30), ...
    poly.referenceResistance()*1.021,'AbsTol',1e-12);
sampled = model.CircuitSpec('rtMode',"table",'tableT_C',[20,40,60], ...
    'tableR_ohm',[3,3.2,3.4]);
verifyEqual(testCase,physics.evalResistance(sampled,30),3.1,'AbsTol',1e-12);
end

function testSeriesParallelAndPWM(testCase)
edge1 = struct('edgeID',int32(1),'ptsMM',[0,0;50,0], ...
    'lengthMM',50,'branchID',int32(1),'isHeating',true);
edge2 = struct('edgeID',int32(2),'ptsMM',[0,10;100,10], ...
    'lengthMM',100,'branchID',int32(2),'isHeating',true);
wireGraph = model.WireGraph([edge1,edge2]);
series = model.CircuitSpec();
curve = physics.computePowerVsTemp(wireGraph,series,[20;80],[13.5,48]);
verifyEqual(testCase,curve.P_HTR_W(1,1),60,'AbsTol',1e-10);
verifyEqual(testCase,curve.P_HTR_W(2,1),53.5714285714,'AbsTol',1e-3);
verifyEqual(testCase,curve.P_HTR_W(1,2),60*(48/13.5)^2,'AbsTol',1e-8);
verifyEqual(testCase,sum(curve.edgePowerW(:,1,1)),curve.P_HTR_W(1,1),'AbsTol',1e-10);
parallel = model.CircuitSpec('topology',"parallel");
state = physics.electricalState(wireGraph,parallel,20,13.5);
verifyEqual(testCase,state.P_HTR_W,60,'AbsTol',1e-10);
verifyEqual(testCase,sum(state.edgePowerW),state.P_HTR_W,'AbsTol',1e-10);
pwm = model.CircuitSpec('topology',"parallel",'dutyCycle',0.4);
statePWM = physics.electricalState(wireGraph,pwm,20,13.5);
verifyEqual(testCase,statePWM.P_HTR_W,24,'AbsTol',1e-10);
end

function testLoggerEnergyAndCopper(testCase)
edge = struct('edgeID',int32(1),'ptsMM',[0,0;100,0], ...
    'lengthMM',100,'branchID',int32(1),'isHeating',true);
wireGraph = model.WireGraph(edge);
thermal = model.ThermalData('t_s',[0;1;2],'V_V',[13;13;13], ...
    'I_A',[4;4;3.5],'T_wire_C',[20;20;20], ...
    'T_cu_C',[20;21;22],'m_cu_kg',0.1,'R_loss_K_W',10);
result = physics.computePowerVsTime(wireGraph,model.CircuitSpec(),thermal);
verifyEqual(testCase,result.P_HTR_W,[52;52;45.5],'AbsTol',1e-12);
verifyEqual(testCase,result.E_HTR_J(end),100.75,'AbsTol',1e-12);
copper = physics.estimateCopperHeatFlow(thermal);
verifyEqual(testCase,copper.Q_Cu_W(2),38.6,'AbsTol',0.02);
end

function testIrregularCopperSamplesAndParameterGuards(testCase)
timeS = [0;0.7;1.9;3.1;4.8;7.0];
thermal = model.ThermalData('t_s',timeS, ...
    'V_V',13.5*ones(size(timeS)), ...
    'I_A',4*ones(size(timeS)), ...
    'T_cu_C',20+2*timeS,'T_amb_C',20, ...
    'm_cu_kg',0.1,'R_loss_K_W',10);
copper = physics.estimateCopperHeatFlow(thermal);
verifyEqual(testCase,copper.Q_Cu_W, ...
    77+0.2*timeS,'AbsTol',1e-6);
verifyError(testCase,@()model.ThermalData('m_cu_kg',-0.1), ...
    'HTRBench:InvalidThermalData');
verifyError(testCase,@()model.ThermalData('t_s',1), ...
    'HTRBench:InvalidLogger');
end

function testParallelROIResistanceAllocation(testCase)
first = struct('edgeID',int32(1),'ptsMM',[-50,0;50,0], ...
    'lengthMM',100,'branchID',int32(1),'isHeating',true);
second = struct('edgeID',int32(2),'ptsMM',[-50,20;50,20], ...
    'lengthMM',100,'branchID',int32(2),'isHeating',true);
item = model.HTRItem("Unequal branches");
item.wireGraph = model.WireGraph([first,second]);
item.circuit = model.CircuitSpec('topology',"parallel", ...
    'branchR20_ohm',[3,6],'R20_ohm',2);
metric = physics.evaluateROIMetrics(item, ...
    model.ROISpec('sizeMM',[40,10]),20,13.5);
verifyEqual(testCase,metric.L_ROI_mm,40,'AbsTol',1e-9);
verifyEqual(testCase,metric.R_ROI_ohm,1.2,'AbsTol',1e-9);
verifyEqual(testCase,metric.P_ROI_W,24.3,'AbsTol',1e-9);
verifyNotEqual(testCase,metric.P_ROI_W, ...
    metric.P_HTR_W*metric.L_ROI_mm/item.wireGraph.totalHeatingLengthMM());
state = physics.electricalState(item.wireGraph,item.circuit,[20,80],13.5);
verifyEqual(testCase,state.edgeResistanceOhm,[3;6.72],'AbsTol',1e-10);
verifyEqual(testCase,sum(state.edgePowerW),state.P_HTR_W,'AbsTol',1e-10);
end

function testOneNodeThermalODE(testCase)
edge = struct('edgeID',int32(1),'ptsMM',[0,0;100,0], ...
    'lengthMM',100,'branchID',int32(1),'isHeating',true);
wireGraph = model.WireGraph(edge);
circuit = model.CircuitSpec('alpha_per_C',0);
timeS = (0:10:100)';
thermal = model.ThermalData('t_s',timeS, ...
    'V_V',13.5*ones(size(timeS)), ...
    'T_wire_C',20*ones(size(timeS)), ...
    'C_th_J_K',100,'R_th_K_W',2);
result = physics.computePowerVsTime(wireGraph,circuit,thermal);
expected = 20+120*(1-exp(-timeS/200));
verifyEqual(testCase,result.T_preview_C,expected,'AbsTol',1e-3);
end
