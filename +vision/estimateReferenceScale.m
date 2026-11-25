function [millimetresPerPixel,mismatchPct] = estimateReferenceScale(pointsPx,distancesMM)
%ESTIMATEREFERENCESCALE Fit one isotropic scale to two arbitrary segments.
validateattributes(pointsPx,{'numeric'}, ...
    {'size',[4,2],'real','finite'});
validateattributes(distancesMM,{'numeric'}, ...
    {'size',[1,2],'real','finite','positive'});
pixelLengths = [norm(pointsPx(2,:)-pointsPx(1,:)), ...
    norm(pointsPx(4,:)-pointsPx(3,:))];
if any(pixelLengths < 2)
    error('HTRBench:InvalidCalibration', ...
        'Reference segments must be at least two pixels long.');
end
millimetresPerPixel = sum(pixelLengths.*distancesMM)/sum(pixelLengths.^2);
relativeErrors = abs(pixelLengths*millimetresPerPixel-distancesMM)./distancesMM;
mismatchPct = 100*max(relativeErrors);
end
