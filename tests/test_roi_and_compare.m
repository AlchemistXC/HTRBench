function tests = test_roi_and_compare
tests = functiontests(localfunctions);
end

function testRotatedSymmetry(testCase)
item = makeItem("Symmetric",60,[300,300]);
for angle = [0,45,90]
    roi = model.ROISpec('angleDeg',angle);
    metric = physics.evaluateROIMetrics(item,roi,20,13.5);
    verifyLessThan(testCase,max(metric.quadrantPower_W)- ...
        min(metric.quadrantPower_W),0.15);
    verifyLessThan(testCase,abs(metric.LR_diff_pct),0.5);
    verifyLessThan(testCase,abs(metric.TB_diff_pct),0.5);
    verifyEqual(testCase,sum(metric.quadrantPower_W),metric.P_ROI_W,'AbsTol',1e-8);
    verifyGreaterThan(testCase,metric.P_diffused_W,0);
end
end

function testDatumAndNormalization(testCase)
project = model.HTRProject("Comparison");
item1 = makeItem("A",60,[300,300]);
item2 = makeItem("B",70,[260,325]);
project.addItem(item1);
project.addItem(item2);
rated = physics.compareHTRs(project,20,"rated_20C");
requiredColumns = ["P_ROI_W","P_diffused_W","Q_Cu_W", ...
    "powerDensity_W_cm2","powerDensity_W_m2", ...
    "Q1_ROI_W","Ring_50mm_P_W"];
verifyTrue(testCase,all(ismember(requiredColumns, ...
    string(rated.summary.Properties.VariableNames))));
verifyEqual(testCase,rated.summary.L_ROI_mm(1), ...
    rated.summary.L_ROI_mm(2),'AbsTol',1e-9);
verifyGreaterThan(testCase,rated.summary.P_ROI_W(2),rated.summary.P_ROI_W(1));
instant = physics.compareHTRs(project,20,"matched_instant_power");
verifyEqual(testCase,instant.summary.P_ROI_W(1), ...
    instant.summary.P_ROI_W(2),'AbsTol',1e-8);
energy = physics.compareHTRs(project,20,"matched_total_energy",100);
verifyEqual(testCase,energy.summary.E_HTR_J,[6000;6000],'AbsTol',1e-8);
verifyEqual(testCase,energy.summary.E_ROI_J(1), ...
    energy.summary.E_ROI_J(2),'AbsTol',1e-6);
folder = tempname;
mkdir(folder);
cleanup = onCleanup(@() rmdir(folder,'s'));
paths = io.exportComparisonReport(project,rated,folder);
verifyTrue(testCase,isfile(paths.csv));
verifyTrue(testCase,isfile(paths.curvePNG));
verifyTrue(testCase,isfile(paths.overlayPNG));
end

function testCirclePolygonAndDensityUnits(testCase)
item = makeItem("Shapes",60,[300,300]);
circle = physics.evaluateROIMetrics(item, ...
    model.ROISpec('shape',"circle",'sizeMM',[40,40]),20,13.5);
verifyEqual(testCase,circle.powerDensity_W_m2/ ...
    circle.powerDensity_W_cm2,1e4,'AbsTol',1e-7);
verifyEqual(testCase,height(circle.ringTable),3);
verifyTrue(testCase,all(diff(circle.ringTable.L_mm) >= 0));
polygon = model.ROISpec('shape',"poly",'sizeMM',[40,40], ...
    'polyVerticesMM',[-20,-20;20,-20;20,20;-20,20]);
polyMetric = physics.evaluateROIMetrics(item,polygon,20,13.5);
rectMetric = physics.evaluateROIMetrics(item,model.ROISpec(),20,13.5);
verifyEqual(testCase,polyMetric.L_ROI_mm,rectMetric.L_ROI_mm,'AbsTol',1e-9);
end

function testQuadrantImbalanceSigns(testCase)
item = model.HTRItem("Offset");
edge = struct('edgeID',int32(1),'ptsMM',[5,5;15,5], ...
    'lengthMM',10,'branchID',int32(1),'isHeating',true);
item.wireGraph = model.WireGraph(edge);
metric = physics.evaluateROIMetrics(item,model.ROISpec(),20,13.5);
verifyGreaterThan(testCase,metric.LR_diff_pct,99);
verifyGreaterThan(testCase,metric.TB_diff_pct,99);
edge.ptsMM = [-15,-5;-5,-5];
item.wireGraph = model.WireGraph(edge);
metric = physics.evaluateROIMetrics(item,model.ROISpec(),20,13.5);
verifyLessThan(testCase,metric.LR_diff_pct,-99);
verifyLessThan(testCase,metric.TB_diff_pct,-99);
end

function item = makeItem(name,powerW,originPx)
item = model.HTRItem(name);
item.calibration = model.CalibrationSpec('widthMM',150,'heightMM',150, ...
    'pxPerMm',4,'originPx',originPx);
pts = {[-30,-10;30,-10],[-30,10;30,10], ...
    [-10,-30;-10,30],[10,-30;10,30]};
edges = struct('edgeID',{},'ptsMM',{},'lengthMM',{},'branchID',{},'isHeating',{});
for k = 1:4
    edges(k) = struct('edgeID',int32(k),'ptsMM',pts{k}, ...
        'lengthMM',60,'branchID',int32(1),'isHeating',true);
end
item.wireGraph = model.WireGraph(edges);
item.circuit = model.CircuitSpec('P20_W',powerW);
t = (0:10:100)';
item.thermal = model.ThermalData('t_s',t,'V_V',13.5*ones(size(t)), ...
    'I_A',(powerW/13.5)*ones(size(t)),'T_wire_C',20*ones(size(t)));
end
