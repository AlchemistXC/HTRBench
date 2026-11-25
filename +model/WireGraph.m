classdef WireGraph
    % Ordered heating-wire polylines in datum-aligned millimetres.
    properties
        edges = struct('edgeID', {}, 'ptsMM', {}, 'lengthMM', {}, ...
            'branchID', {}, 'isHeating', {})
    end
    properties (SetAccess = private)
        endpointCount = 0
        branchpointCount = 0
        disconnectedComponentCount = 0
    end
    methods
        function obj = WireGraph(edges, endpointCount, branchpointCount, componentCount)
            if nargin >= 1 && ~isempty(edges), obj.edges = edges; end
            if nargin >= 2, obj.endpointCount = endpointCount; end
            if nargin >= 3, obj.branchpointCount = branchpointCount; end
            if nargin >= 4, obj.disconnectedComponentCount = componentCount; end
            obj.validate();
        end
        function totalMM = totalHeatingLengthMM(obj)
            totalMM = 0;
            for k = 1:numel(obj.edges)
                if obj.edges(k).isHeating
                    totalMM = totalMM + obj.edges(k).lengthMM;
                end
            end
        end
        function totalMM = branchHeatingLengthMM(obj, branchID)
            totalMM = 0;
            for k = 1:numel(obj.edges)
                if obj.edges(k).isHeating && obj.edges(k).branchID == branchID
                    totalMM = totalMM + obj.edges(k).lengthMM;
                end
            end
        end
        function validate(obj)
            required = {'edgeID','ptsMM','lengthMM','branchID','isHeating'};
            if ~isstruct(obj.edges) || ~all(isfield(obj.edges, required))
                error('HTRBench:InvalidWireGraph', 'Wire edges have missing fields.');
            end
            for k = 1:numel(obj.edges)
                edge = obj.edges(k);
                validateattributes(edge.ptsMM, {'numeric'}, {'2d','ncols',2,'real','finite'});
                if size(edge.ptsMM, 1) < 2
                    error('HTRBench:InvalidWireGraph', 'Every edge needs at least two points.');
                end
                validateattributes(edge.lengthMM, {'numeric'}, {'scalar','real','finite','nonnegative'});
                geometricMM = sum(vecnorm(diff(edge.ptsMM),2,2));
                if abs(edge.lengthMM-geometricMM) > max(1e-6,0.001*geometricMM)
                    error('HTRBench:InvalidWireGraph', ...
                        'Edge length must equal its ordered polyline arc length.');
                end
                validateattributes(edge.branchID, {'numeric'}, {'scalar','integer','positive'});
                if ~isscalar(edge.isHeating)
                    error('HTRBench:InvalidWireGraph', 'isHeating must be scalar.');
                end
            end
        end
    end
end
