function tests = test_carrier_calibration
tests = functiontests(localfunctions);
end

function testRoundedIrregularCarrier(testCase)
[x,y] = meshgrid(1:320,1:240);
carrier = ((x-160)/105).^2+((y-120)/82).^2 <= 1;
carrier = carrier & ~(x > 215 & y < 100);
photo = uint8(245*ones(240,320,3));
for channel = 1:3
    plane = photo(:,:,channel);
    plane(carrier) = 175;
    photo(:,:,channel) = plane;
end
detected = vision.detectCarrier(photo);
intersection = nnz(detected & carrier);
unionArea = nnz(detected | carrier);
verifyGreaterThan(testCase,intersection/unionArea,0.94);
verifyFalse(testCase,detected(1,1));
verifyTrue(testCase,detected(120,160));
end

function testTwoArbitraryReferencesSetScale(testCase)
points = [30,30;130,30;50,50;110,130];
distancesMM = [50,50];
[scale,mismatch] = vision.estimateReferenceScale(points,distancesMM);
verifyEqual(testCase,scale,0.5,'AbsTol',1e-12);
verifyEqual(testCase,mismatch,0,'AbsTol',1e-12);
calibration = model.CalibrationSpec('method',"scale", ...
    'referencePairsPx',points,'referenceDistancesMM',distancesMM, ...
    'pxPerMm',2);
photo = uint8(ones(240,320)*180);
carrier = false(240,320);
carrier(45:195,60:250) = true;
[rectified,calibration,warpedMask] = vision.rectifyHTRImage( ...
    photo,calibration,carrier);
verifySize(testCase,rectified,[240,320]);
verifySize(testCase,warpedMask,[240,320]);
verifyTrue(testCase,warpedMask(120,160));
verifyEqual(testCase,calibration.widthMM,160,'AbsTol',1e-12);
verifyTrue(testCase,calibration.isCalibrated);
end

function testProjectiveQualityCheck(testCase)
corners = [20,20;220,30;210,180;30,170];
calibration = model.CalibrationSpec('movingPtsPx',corners, ...
    'widthMM',100,'heightMM',80,'pxPerMm',2, ...
    'referencePairsPx',[corners(1,:);corners(2,:); ...
    corners(2,:);corners(3,:)], ...
    'referenceDistancesMM',[100,80]);
photo = uint8(ones(220,260)*200);
[rectified,calibration] = vision.rectifyHTRImage(photo,calibration);
verifyGreaterThan(testCase,size(rectified,1),160);
verifyGreaterThan(testCase,size(rectified,2),200);
verifyLessThan(testCase,calibration.scaleMismatchPct,1e-9);
calibration.referenceDistancesMM = [80,80];
verifyGreaterThan(testCase,vision.calibrationError(calibration),5);
end

function testInternalReferenceRetainsFullCarrier(testCase)
photo = uint8(ones(300,400)*200);
carrier = false(300,400);
carrier(30:270,40:360) = true;
calibration = model.CalibrationSpec('movingPtsPx', ...
    [100,100;200,100;200,200;100,200], ...
    'widthMM',50,'heightMM',50,'pxPerMm',2);
[rectified,calibration,warpedMask] = vision.rectifyHTRImage( ...
    photo,calibration,carrier);
verifyGreaterThan(testCase,size(rectified,1),200);
verifyGreaterThan(testCase,size(rectified,2),300);
verifyGreaterThan(testCase,nnz(warpedMask),70000);
verifyEqual(testCase,calibration.rectifiedSizePx, ...
    [size(rectified,2),size(rectified,1)]);
pointsMM = vision.pxToPhysicalMM([200,120;290,120],calibration);
edge = struct('edgeID',int32(1),'ptsMM',pointsMM, ...
    'lengthMM',norm(diff(pointsMM)),'branchID',int32(1), ...
    'isHeating',true);
wireGraph = model.WireGraph(edge,2,0,1);
gridData = vision.computeLineDensityGrid(wireGraph,calibration,1,10);
verifyGreaterThan(testCase,sum(gridData.heatSourceW(:)),9.9);
end

function testCarrierFailureIsExplicit(testCase)
photo = uint8(ones(120,160,3)*220);
verifyError(testCase,@()vision.detectCarrier(photo), ...
    'HTRBench:CarrierNotFound');
end

function testExamplePhotoExcludesLeadWires(testCase)
root = fileparts(fileparts(mfilename('fullpath')));
photo = imread(fullfile(root,'htr_photo_generated.png'));
mask = vision.detectCarrier(photo);
[rows,columns] = find(mask);
verifyLessThan(testCase,max(rows),0.93*size(photo,1));
verifyGreaterThan(testCase,min(columns),0.1*size(photo,2));
verifyGreaterThan(testCase,nnz(mask),0.5*numel(mask));
end
