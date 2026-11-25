function mismatchPct = calibrationError(calibration)
%CALIBRATIONERROR Compare transformed reference lengths with measurements.
if isempty(calibration.referencePairsPx) || ...
        isempty(calibration.referenceDistancesMM)
    mismatchPct = NaN;
    return;
end
points = calibration.referencePairsPx;
[x,y] = transformPointsForward(calibration.tform,points(:,1),points(:,2));
warped = [x,y]/calibration.pxPerMm;
measured = [norm(warped(2,:)-warped(1,:)), ...
    norm(warped(4,:)-warped(3,:))];
mismatchPct = 100*max(abs(measured-calibration.referenceDistancesMM) ...
    ./calibration.referenceDistancesMM);
end
