function [wireMask, nonHeatingMask] = editMaskBrush(wireMask, nonHeatingMask, strokePx, radiusPx, mode)
%EDITMASKBRUSH Apply one stateless round-brush stroke to binary masks.
if ~isequal(size(wireMask), size(nonHeatingMask))
    error('HTRBench:InvalidMask', 'Masks must have the same size.');
end
validateattributes(strokePx, {'numeric'}, {'2d','ncols',2,'real','finite'});
validateattributes(radiusPx, {'numeric'}, {'scalar','real','finite','positive'});
if isempty(strokePx), return; end
mode = string(mode);
if ~ismember(mode, ["AddWire","EraseWire","MarkNonHeating","EraseNonHeating"])
    error('HTRBench:InvalidBrush', 'Unknown brush mode.');
end
paint = false(size(wireMask));
for segment = 1:max(1,size(strokePx,1)-1)
    a = strokePx(segment,:);
    b = strokePx(min(segment+1,size(strokePx,1)),:);
    count = max(1,ceil(norm(b-a)*2));
    for t = linspace(0,1,count+1)
        center = a + t*(b-a);
        xMin = max(1,floor(center(1)-radiusPx));
        xMax = min(size(paint,2),ceil(center(1)+radiusPx));
        yMin = max(1,floor(center(2)-radiusPx));
        yMax = min(size(paint,1),ceil(center(2)+radiusPx));
        if xMin > xMax || yMin > yMax, continue; end
        [xGrid,yGrid] = meshgrid(xMin:xMax,yMin:yMax);
        disk = (xGrid-center(1)).^2 + (yGrid-center(2)).^2 <= radiusPx^2;
        paint(yMin:yMax,xMin:xMax) = paint(yMin:yMax,xMin:xMax) | disk;
    end
end
switch mode
    case "AddWire"
        wireMask(paint) = true;
    case "EraseWire"
        wireMask(paint) = false;
        nonHeatingMask(paint) = false;
    case "MarkNonHeating"
        nonHeatingMask(paint & wireMask) = true;
    case "EraseNonHeating"
        nonHeatingMask(paint) = false;
end
end
