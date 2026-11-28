function tests = test_v2_geometry_thermal
tests = functiontests(localfunctions);
end

function testRotatedRectangleAndCircleExact(testCase)
roi = model.ROISpec('shape',"rect",'sizeMM',[20,10], ...
    'angleDeg',37);
direction = [cosd(37),sind(37)];
first = -30*direction;
last = 30*direction;
intervals = physics.clipSegmentToROI(first,last,roi);
verifyEqual(testCase,60*sum(diff(intervals,1,2)),20,'AbsTol',1e-12);
circle = model.ROISpec('shape',"circle",'sizeMM',[20,20]);
intervals = physics.clipSegmentToROI([-20,6],[20,6],circle);
verifyEqual(testCase,40*sum(diff(intervals,1,2)),16,'AbsTol',1e-12);
verifyEmpty(testCase,physics.clipSegmentToROI([-20,10],[20,10],circle));
end

function testConcavePolygonMultipleEntries(testCase)
roi = model.ROISpec('shape',"poly",'centerMM',[2,2], ...
    'sizeMM',[4,4], ...
    'polyVerticesMM',[0,0;4,0;4,4;3,4;3,1;1,1;1,4;0,4]);
intervals = physics.clipSegmentToROI([-1,2],[5,2],roi);
verifyEqual(testCase,intervals,[1/6,2/6;4/6,5/6],'AbsTol',1e-12);
verifyEqual(testCase,6*sum(diff(intervals,1,2)),2,'AbsTol',1e-12);
end

function testPolygonRotationChangesClipping(testCase)
roi = model.ROISpec('shape',"poly",'sizeMM',[20,4], ...
    'angleDeg',90,'polyVerticesMM',[-10,-2;10,-2;10,2;-10,2]);
vertices = roi.worldVertices();
verifyEqual(testCase,max(vertices(:,1))-min(vertices(:,1)),4, ...
    'AbsTol',1e-12);
verifyTrue(testCase,physics.pointInROI([0,8],roi));
verifyFalse(testCase,physics.pointInROI([8,0],roi));
intervals = physics.clipSegmentToROI([-20,0],[20,0],roi);
verifyEqual(testCase,40*sum(diff(intervals,1,2)),4, ...
    'AbsTol',1e-12);
end

function testQuadrantPowerAtExactAxes(testCase)
item = model.HTRItem("Axis crossing");
edge = struct('edgeID',int32(1),'ptsMM',[-30,0;30,0], ...
    'lengthMM',60,'branchID',int32(1),'isHeating',true);
item.wireGraph = model.WireGraph(edge);
roi = model.ROISpec('shape',"rect",'sizeMM',[20,20]);
metric = physics.evaluateROIMetrics(item,roi,20,13.5);
verifyEqual(testCase,metric.L_ROI_mm,20,'AbsTol',1e-12);
verifyEqual(testCase,metric.wireEntryCount,1);
verifyEqual(testCase,metric.quadrantPower_W, ...
    repmat(metric.P_ROI_W/4,1,4),'AbsTol',1e-9);
end

function testMaskedDiffusionConservesSourcePower(testCase)
sourceW = zeros(40,40);
sourceW(1,1) = 5;
sourceW(18,20) = 3;
gridData = struct('heatSourceW',sourceW,'cellSizeMM',1, ...
    'xMM',0.5:39.5,'yMM',0.5:39.5);
mask = false(40,40);
mask(1:25,1:25) = true;
mask(10:12,10:12) = false;
result = physics.computeGaussianHeatMap(gridData,6,0.7,mask,"masked");
verifyEqual(testCase,sum(result.P_diffused_cell_W(:)),5.6,'AbsTol',1e-6);
verifyEqual(testCase,result.P_diffused_cell_W(~mask), ...
    zeros(nnz(~mask),1),'AbsTol',1e-12);
legacy = physics.computeGaussianHeatMap(gridData,6,0.7,mask,"legacy");
verifyLessThan(testCase,sum(legacy.P_diffused_cell_W(:)),5.6);
end

function testPreviewAgreesWithFullMetrics(testCase)
item = model.HTRItem("Preview");
edge = struct('edgeID',int32(1),'ptsMM',[-30,3;30,3], ...
    'lengthMM',60,'branchID',int32(1),'isHeating',true);
item.wireGraph = model.WireGraph(edge);
roi = model.ROISpec('shape',"circle",'sizeMM',[20,20]);
prepared = physics.prepareROIEvaluation(item,20,13.5);
preview = physics.previewROIMetrics(item,roi,prepared);
metric = physics.evaluateROIMetrics(item,roi,20,13.5,prepared);
verifyEqual(testCase,preview.L_ROI_mm,metric.L_ROI_mm,'AbsTol',1e-12);
verifyEqual(testCase,preview.P_ROI_W,metric.P_ROI_W,'AbsTol',1e-12);
verifyEqual(testCase,preview.P_diffused_W,metric.P_diffused_W, ...
    'AbsTol',1e-12);
end

function testDirtyTopologyBlocksSaveUntilRebuilt(testCase)
item = model.HTRItem("Edited");
item.calibration.isCalibrated = true;
item.calibration.movingPtsPx = [0,0;100,0;100,100;0,100];
item.wireMask = false(100,100);
item.wireMask(50,20:80) = true;
item.nonHeatingMask = false(100,100);
item.wireGraphDirty = true;
project = model.HTRProject("Dirty project");
project.addItem(item);
path = [tempname,'.mat'];
cleanup = onCleanup(@()deleteIfPresent(path));
verifyError(testCase,@()io.saveProject(project,path), ...
    'HTRBench:StaleTopology');
item.rebuildTopology();
verifyFalse(testCase,item.wireGraphDirty);
verifyNotEmpty(testCase,item.wireGraph.edges);
io.saveProject(project,path);
verifyTrue(testCase,isfile(path));
end

function deleteIfPresent(path)
if isfile(path), delete(path); end
end
