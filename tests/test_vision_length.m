function tests = test_vision_length
tests = functiontests(localfunctions);
end

function testCoordinateRoundTrip(testCase)
calibration = model.CalibrationSpec('widthMM',150,'heightMM',150, ...
    'pxPerMm',4,'originPx',[307.2,284.6],'xAxisAngleDeg',23);
points = [-45,-20;0,0;37,51];
recovered = vision.pxToPhysicalMM(vision.physicalMMToPx(points,calibration),calibration);
verifyLessThan(testCase,max(abs(recovered(:)-points(:))),1e-9);
end

function testPerspectiveRectification(testCase)
imageData = uint8(ones(100,200)*200);
calibration = model.CalibrationSpec('movingPtsPx', ...
    [1,1;200,1;200,100;1,100], ...
    'widthMM',50,'heightMM',25,'pxPerMm',4);
[rectified,calibration] = vision.rectifyHTRImage(imageData,calibration);
verifySize(testCase,rectified,[100,200]);
verifyTrue(testCase,calibration.isCalibrated);
verifyEqual(testCase,calibration.originPx,[100,50]);
end

function testSyntheticWireLengths(testCase)
rng(14);
calibration = model.CalibrationSpec('widthMM',150,'heightMM',150, ...
    'pxPerMm',4,'originPx',[300,300]);
for shape = ["horizontal","diagonal","sine","circle"]
    switch shape
        case "horizontal"
            points = [linspace(-50,50,2001)',zeros(2001,1)];
            trueLength = 100;
        case "diagonal"
            points = [linspace(-40,40,2001)',linspace(-40,40,2001)'];
            trueLength = 80*sqrt(2);
        case "sine"
            x = linspace(-50,50,2001)';
            y = 10*sin(2*pi*x/40);
            points = [x,y];
            trueLength = sum(vecnorm(diff(points),2,2));
        case "circle"
            angle = linspace(0,2*pi,3001)';
            points = 35*[cos(angle),sin(angle)];
            trueLength = 2*pi*35;
    end
    mask = false(600,600);
    pixels = vision.physicalMMToPx(points,calibration);
    x = round(pixels(:,1));
    y = round(pixels(:,2));
    valid = x >= 1 & x <= 600 & y >= 1 & y <= 600;
    mask(sub2ind(size(mask),y(valid),x(valid))) = true;
    mask = imdilate(mask,strel('disk',1));
    for noiseLevel = [0,0.012]
        imageData = 0.9*ones(size(mask))+noiseLevel*randn(size(mask));
        imageData(mask) = 0.08;
        extracted = vision.extractWireClassical(imageData, ...
            'thicknessPxRange',2:4,'minAreaPx',5,'closeRadiusPx',1);
        wireGraph = vision.skeletonToWireGraph(extracted,calibration);
        measured = wireGraph.totalHeatingLengthMM();
        relativeError = abs(measured-trueLength)/trueLength;
        verifyLessThan(testCase,relativeError,0.02, ...
            sprintf('%s, noise=%g, measured=%g, truth=%g',shape,noiseLevel,measured,trueLength));
    end
end
end

function testBrush(testCase)
wireMask = false(30,30);
nonHeating = false(30,30);
[wireMask,nonHeating] = vision.editMaskBrush(wireMask,nonHeating,[5,5;25,25],2,"AddWire");
verifyTrue(testCase,wireMask(15,15));
[~,nonHeating] = vision.editMaskBrush(wireMask,nonHeating,[15,15],2,"MarkNonHeating");
verifyTrue(testCase,nonHeating(15,15));
end

function testColdLeadAndGridConservation(testCase)
calibration = model.CalibrationSpec('widthMM',150,'heightMM',150, ...
    'pxPerMm',4,'originPx',[300,300]);
mask = false(600,600);
mask(300,100:500) = true;
cold = false(size(mask));
cold(300,100:360) = true;
wireGraph = vision.skeletonToWireGraph(mask,calibration,cold);
verifyEqual(testCase,numel(wireGraph.edges),1);
verifyFalse(testCase,wireGraph.edges(1).isHeating);
verifyEqual(testCase,wireGraph.totalHeatingLengthMM(),0);
edge = struct('edgeID',int32(1),'ptsMM',[-10,0;10,0], ...
    'lengthMM',20,'branchID',int32(1),'isHeating',true);
grid = vision.computeLineDensityGrid(model.WireGraph(edge),calibration,1,10);
verifyEqual(testCase,sum(grid.lineLengthMM(:)),20,'AbsTol',1e-9);
verifyEqual(testCase,sum(grid.heatSourceW(:)),10,'AbsTol',1e-9);
heat = physics.computeGaussianHeatMap(grid,8,0.65);
verifyGreaterThan(testCase,sum(heat.P_diffused_cell_W(:)),6.4);
end

function testONNXGuard(testCase)
try
    vision.extractWireONNX(zeros(32), ...
        fullfile(tempdir,'missing_htrbench_model.onnx'));
    verifyFail(testCase,'A missing model or toolbox should be rejected.');
catch exception
    verifyTrue(testCase,ismember(string(exception.identifier), ...
        ["HTRBench:MissingToolbox","HTRBench:MissingModel"]));
end
end
