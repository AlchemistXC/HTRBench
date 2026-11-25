function inside = pointInROI(pointsMM, roi)
%POINTINROI Test datum-aligned points against a rotated physical ROI.
if isempty(pointsMM)
    inside = false(0,1);
    return;
end
validateattributes(pointsMM, {'numeric'}, {'2d','ncols',2,'real','finite'});
delta = pointsMM-roi.centerMM;
c = cosd(roi.angleDeg);
s = sind(roi.angleDeg);
local = [c*delta(:,1)+s*delta(:,2), ...
    -s*delta(:,1)+c*delta(:,2)];
switch string(roi.shape)
    case "rect"
        inside = abs(local(:,1)) <= roi.sizeMM(1)/2 & ...
            abs(local(:,2)) <= roi.sizeMM(2)/2;
    case "circle"
        inside = hypot(local(:,1),local(:,2)) <= roi.sizeMM(1)/2;
    case "poly"
        vertices = roi.polyVerticesMM-roi.centerMM;
        rotated = [c*vertices(:,1)+s*vertices(:,2), ...
            -s*vertices(:,1)+c*vertices(:,2)];
        inside = inpolygon(local(:,1),local(:,2),rotated(:,1),rotated(:,2));
    otherwise
        error('HTRBench:InvalidROI', 'Unknown ROI shape.');
end
inside = inside(:);
end
