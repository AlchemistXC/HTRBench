function intervals = clipSegmentToROI(first, last, roi)
%CLIPSEGMENTTOROI Exact parameter intervals inside a physical ROI.
% Each row [t0,t1] describes first+t*(last-first), 0<=t0<t1<=1.
validateattributes(first,{'numeric'},{'size',[1,2],'real','finite'});
validateattributes(last,{'numeric'},{'size',[1,2],'real','finite'});
roi.validate();
delta = last-first;
if dot(delta,delta) <= eps
    intervals = zeros(0,2);
    return;
end
switch string(roi.shape)
    case "rect"
        angleCos = cosd(roi.angleDeg);
        angleSin = sind(roi.angleDeg);
        transform = [angleCos,angleSin;-angleSin,angleCos];
        startLocal = (transform*(first-roi.centerMM)')';
        deltaLocal = (transform*delta')';
        halfSize = roi.sizeMM/2;
        lower = 0;
        upper = 1;
        for axisIndex = 1:2
            if abs(deltaLocal(axisIndex)) <= eps(max(1,abs(startLocal(axisIndex))))
                if abs(startLocal(axisIndex)) > halfSize(axisIndex)
                    intervals = zeros(0,2);
                    return;
                end
            else
                roots = ([-halfSize(axisIndex),halfSize(axisIndex)] - ...
                    startLocal(axisIndex))/deltaLocal(axisIndex);
                lower = max(lower,min(roots));
                upper = min(upper,max(roots));
            end
        end
        if upper-lower > 1e-12
            intervals = [lower,upper];
        else
            intervals = zeros(0,2);
        end
    case "circle"
        offset = first-roi.centerMM;
        coefficientA = dot(delta,delta);
        coefficientB = 2*dot(offset,delta);
        coefficientC = dot(offset,offset)-(roi.sizeMM(1)/2)^2;
        discriminant = coefficientB^2-4*coefficientA*coefficientC;
        if discriminant <= 0
            if coefficientC < 0
                intervals = [0,1];
            else
                intervals = zeros(0,2);
            end
            return;
        end
        roots = sort((-coefficientB+[-1,1]*sqrt(discriminant))/ ...
            (2*coefficientA));
        lower = max(0,roots(1));
        upper = min(1,roots(2));
        if upper-lower > 1e-12
            intervals = [lower,upper];
        else
            intervals = zeros(0,2);
        end
    case "poly"
        vertices = roi.worldVertices();
        count = size(vertices,1);
        parameters = [0;1];
        for k = 1:count
            boundaryStart = vertices(k,:);
            boundaryDelta = vertices(mod(k,count)+1,:)-boundaryStart;
            denominator = cross2(delta,boundaryDelta);
            offset = boundaryStart-first;
            if abs(denominator) <= 1e-12*max(1,norm(delta)*norm(boundaryDelta))
                if abs(cross2(offset,delta)) <= 1e-12*max(1,norm(delta))
                    projection = dot(offset,delta)/dot(delta,delta);
                    endProjection = dot(boundaryStart+boundaryDelta-first,delta)/ ...
                        dot(delta,delta);
                    parameters = [parameters;projection;endProjection]; %#ok<AGROW>
                end
                continue;
            end
            parameter = cross2(offset,boundaryDelta)/denominator;
            edgeParameter = cross2(offset,delta)/denominator;
            if parameter >= -1e-12 && parameter <= 1+1e-12 && ...
                    edgeParameter >= -1e-12 && edgeParameter <= 1+1e-12
                parameters(end+1,1) = parameter; %#ok<AGROW>
            end
        end
        parameters = sort(max(0,min(1,parameters)));
        parameters = parameters([true;diff(parameters)>1e-11]);
        intervals = zeros(0,2);
        for k = 1:numel(parameters)-1
            lower = parameters(k);
            upper = parameters(k+1);
            if upper-lower <= 1e-12, continue; end
            midpoint = first+0.5*(lower+upper)*delta;
            if physics.pointInROI(midpoint,roi)
                intervals(end+1,:) = [lower,upper]; %#ok<AGROW>
            end
        end
        if size(intervals,1) > 1
            merged = intervals(1,:);
            for k = 2:size(intervals,1)
                if intervals(k,1)-merged(end,2) <= 1e-11
                    merged(end,2) = intervals(k,2);
                else
                    merged(end+1,:) = intervals(k,:); %#ok<AGROW>
                end
            end
            intervals = merged;
        end
    otherwise
        error('HTRBench:InvalidROI','Unknown ROI shape.');
end
end

function value = cross2(first,second)
value = first(1)*second(2)-first(2)*second(1);
end
