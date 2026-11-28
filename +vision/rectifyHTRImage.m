function [rectified,calibration,carrierMask] = rectifyHTRImage( ...
        rawImage,calibration,rawCarrierMask)
%RECTIFYHTRIMAGE Warp a planar photo by measured scale or four-point geometry.
if ~isa(calibration,'model.CalibrationSpec') || isempty(rawImage)
    error('HTRBench:InvalidCalibration', ...
        'An image and model.CalibrationSpec are required.');
end
if nargin < 3, rawCarrierMask = []; end
calibration.validate();
switch string(calibration.method)
    case "scale"
        if isempty(calibration.referencePairsPx) || ...
                isempty(calibration.referenceDistancesMM)
            error('HTRBench:InvalidCalibration', ...
                'Two measured reference segments are required.');
        end
        [millimetresPerPixel,calibration.scaleMismatchPct] = ...
            vision.estimateReferenceScale(calibration.referencePairsPx, ...
            calibration.referenceDistancesMM);
        factor = millimetresPerPixel*calibration.pxPerMm;
        widthPx = max(2,round(size(rawImage,2)*factor));
        heightPx = max(2,round(size(rawImage,1)*factor));
        calibration.tform = affine2d([factor,0,0;0,factor,0;0,0,1]);
        calibration.widthMM = widthPx/calibration.pxPerMm;
        calibration.heightMM = heightPx/calibration.pxPerMm;
        calibration.originPx = [widthPx,heightPx]/2;
        calibration.xAxisAngleDeg = 0;
        calibration.outputOffsetPx = [0,0];
        worldStart = [0,0];
    case "projective"
        if isempty(calibration.movingPtsPx)
            error('HTRBench:InvalidCalibration', ...
                'Four source points are required for projective correction.');
        end
        widthPx = round(calibration.widthMM*calibration.pxPerMm);
        heightPx = round(calibration.heightMM*calibration.pxPerMm);
        if min(widthPx,heightPx) < 2
            error('HTRBench:InvalidCalibration', ...
                'Calibrated dimensions must span at least two pixels.');
        end
        source = calibration.movingPtsPx;
        edges = diff([source;source(1,:)],1,1);
        turns = edges(:,1).*edges([2:4,1],2) - ...
            edges(:,2).*edges([2:4,1],1);
        if ~(all(turns > 1) || all(turns < -1)) || ...
                polyarea(source(:,1),source(:,2)) < 25
            error('HTRBench:InvalidCalibration', ...
                'Four points must form a convex, nondegenerate quadrilateral.');
        end
        fixedPtsPx = [0,0;widthPx,0;widthPx,heightPx;0,heightPx];
        if exist('fitgeotform2d','file') == 2
            calibration.tform = fitgeotform2d( ...
                calibration.movingPtsPx,fixedPtsPx,'projective');
        else
            calibration.tform = fitgeotrans( ...
                calibration.movingPtsPx,fixedPtsPx,'projective');
        end
        calibration.scaleMismatchPct = vision.calibrationError(calibration);
        if isempty(rawCarrierMask)
            columnLimits = [1,size(rawImage,2)];
            rowLimits = [1,size(rawImage,1)];
        else
            [rows,columns] = find(rawCarrierMask);
            columnLimits = [min(columns),max(columns)];
            rowLimits = [min(rows),max(rows)];
        end
        bounds = [columnLimits(1),rowLimits(1); ...
            columnLimits(2),rowLimits(1); ...
            columnLimits(2),rowLimits(2); ...
            columnLimits(1),rowLimits(2)];
        [mappedX,mappedY] = transformPointsForward( ...
            calibration.tform,bounds(:,1),bounds(:,2));
        if any(~isfinite([mappedX;mappedY]))
            error('HTRBench:InvalidCalibration', ...
                'The perspective transform is singular over the carrier.');
        end
        worldStart = [floor(min(mappedX)+1e-8),floor(min(mappedY)+1e-8)];
        worldEnd = [ceil(max(mappedX)-1e-8),ceil(max(mappedY)-1e-8)];
        outputSize = worldEnd-worldStart;
        if any(outputSize < 2) || ...
                any(outputSize > 8*[size(rawImage,2),size(rawImage,1)])
            error('HTRBench:InvalidCalibration', ...
                'The chosen quadrilateral produces an implausible image size.');
        end
        widthPx = outputSize(1);
        heightPx = outputSize(2);
        calibration.originPx = calibration.originPx + ...
            calibration.outputOffsetPx-worldStart;
        calibration.outputOffsetPx = worldStart;
end
reference = imref2d([heightPx,widthPx], ...
    [worldStart(1),worldStart(1)+widthPx], ...
    [worldStart(2),worldStart(2)+heightPx]);
rectified = imwarp(rawImage,calibration.tform,'OutputView',reference);
calibration.rectifiedSizePx = [widthPx,heightPx];
carrierMask = [];
if ~isempty(rawCarrierMask)
    if ~isequal(size(rawCarrierMask),[size(rawImage,1),size(rawImage,2)])
        error('HTRBench:InvalidMask', ...
            'Carrier mask size must match the source photo.');
    end
    carrierMask = imwarp(logical(rawCarrierMask),calibration.tform, ...
        'nearest','OutputView',reference);
end
calibration.isCalibrated = true;
end
