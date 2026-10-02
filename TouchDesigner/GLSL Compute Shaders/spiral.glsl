// A -> B spiral bridge

//float turns = 4.0;
//float radius = 0.1;
//float phase = 0.0;

float PI = 3.14;
float TAU = 2 * PI;

void main()
{
    uint id = TDIndex();

    if (id >= TDNumElements())
        return;

    // Endpoints
    vec3 A = TDInPoint_P(1, 0);
    vec3 B = TDInPoint_P(1, 1);

    // Normalized position along the bridge
    float t = float(id) / float(TDNumElements() - 1);

    // A -> B direction
    vec3 axis = normalize(B - A);

    // Construct a perpendicular coordinate system
    vec3 up = vec3(0.0, 1.0, 0.0);

    // Avoid degeneracy when A -> B is vertical
    if (abs(dot(axis, up)) > 0.99)
        up = vec3(1.0, 0.0, 0.0);

    vec3 side = normalize(cross(axis, up));
    vec3 normal = normalize(cross(side, axis));

    // Spiral
    float angle = t * TAU * turns + phase;

    // Taper radius to zero at both endpoints
    float r = sin(t * PI) * radius;

    float x = cos(angle) * r;
    float y = sin(angle) * r;

    // Position along A -> B + spiral offset
    vec3 new_P = mix(A, B, t)
           + side * x
           + normal * y;

    // Write position
    oTDPoint_P[id] = new_P;
}

