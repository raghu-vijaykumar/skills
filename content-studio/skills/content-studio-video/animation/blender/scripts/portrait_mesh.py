"""Editable anime character construction primitives for Blender.

The face is one continuous surface in local head coordinates. The eyes, ink
and brows are separate editable patches for later performance controls.
"""
from math import atan2, cos, exp, pi, sin, sqrt
import bpy
from mathutils import Vector


def rgb(hex_color):
    return tuple((int(hex_color[i:i+2], 16) / 255.) ** 2.2 for i in (0, 2, 4)) + (1.,)


def paint(name, colors):
    """Cel bands from actual world normals, including a warm silhouette light."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = rgb(colors[len(colors)//2])
    tree = mat.node_tree
    tree.nodes.clear()
    node, link = tree.nodes.new, tree.links.new
    output = node('ShaderNodeOutputMaterial')
    surface = node('ShaderNodeEmission')
    link(surface.outputs[0], output.inputs['Surface'])
    if len(colors) == 1:
        surface.inputs[0].default_value = rgb(colors[0])
        return mat
    normal = node('ShaderNodeNewGeometry').outputs['Normal']
    dot = node('ShaderNodeVectorMath')
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = (-.82, -.475, .31)
    link(normal, dot.inputs[0])
    remap = node('ShaderNodeMath')
    remap.operation = 'MULTIPLY_ADD'
    remap.inputs[1].default_value = .5
    remap.inputs[2].default_value = .5
    link(dot.outputs['Value'], remap.inputs[0])
    ramp = node('ShaderNodeValToRGB')
    band = ramp.color_ramp
    band.interpolation = 'LINEAR'
    band.elements.remove(band.elements[1])
    for i, (stop, color) in enumerate(zip([0, .22, .456, .855, .976], colors)):
        if i:
            band.elements.new(stop-.037).color = rgb(colors[i-1])
        e = band.elements.new(stop) if i else band.elements[0]
        e.color = rgb(color)
    link(remap.outputs[0], ramp.inputs[0])
    if name in ('skin', 'gold', 'hair', 'wood'):
        # Camera-relative grazing ink keeps the profile readable on turns.
        edge = node('ShaderNodeLayerWeight')
        edge.inputs['Blend'].default_value = .5
        line = node('ShaderNodeMath')
        line.operation = 'GREATER_THAN'
        line.inputs[1].default_value = .865 if name == 'skin' else .806
        link(edge.outputs['Facing'], line.inputs[0])
        mix = node('ShaderNodeMixRGB')
        mix.inputs[2].default_value = rgb('21162b')
        link(line.outputs[0], mix.inputs[0])
        link(ramp.outputs[0], mix.inputs[1])
        link(mix.outputs[0], surface.inputs[0])
        edge.location, line.location, mix.location = (155,-475),(410,-475),(700,-445)
    else:
        link(ramp.outputs[0], surface.inputs[0])
    for i, n in enumerate([dot, remap, ramp, surface, output]):
        n.location = (i*320, 0)
    normal.node.location = (-260, 0)
    return mat


def mesh(label, vertices, faces, material, smooth=True):
    data = bpy.data.meshes.new(label)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(label, data)
    bpy.context.collection.objects.link(obj)
    data.materials.append(material)
    for polygon in data.polygons:
        polygon.use_smooth = smooth
    return obj


def oval(label, center, axes, material, segments=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=segments//2, location=center)
    obj = bpy.context.object
    obj.name = label
    obj.scale = axes
    obj.data.materials.append(material)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def stroke(label, points, width, material, radii=None):
    """Use real tapered curves, with editable control points and thickness."""
    data = bpy.data.curves.new(label, 'CURVE')
    data.dimensions = '3D'
    data.resolution_u = 8
    data.bevel_depth = width
    data.bevel_resolution = 3
    data.use_fill_caps = True
    spline = data.splines.new('BEZIER')
    spline.bezier_points.add(len(points)-1)
    for i, (p, co) in enumerate(zip(spline.bezier_points, points)):
        p.co = co
        p.handle_left_type = p.handle_right_type = 'AUTO'
        p.radius = radii[i] if radii else 1
    obj = bpy.data.objects.new(label, data)
    data.materials.append(material)
    bpy.context.collection.objects.link(obj)
    return obj


def sample(rows, z):
    """Cubic interpolation of cross sections with nonuniform vertical spacing."""
    if z <= rows[0][0]:
        return rows[0][1:]
    if z >= rows[-1][0]:
        return rows[-1][1:]
    i = next(j for j in range(len(rows)-1) if rows[j+1][0] >= z)
    a, b = rows[i], rows[i+1]
    prev, nxt = rows[max(i-1, 0)], rows[min(i+2, len(rows)-1)]
    h = b[0]-a[0]
    t = (z-a[0])/h
    def value(j):
        u = (b[j]-prev[j])*h/(b[0]-prev[0])
        v = (nxt[j]-a[j])*h/(nxt[0]-a[0])
        return (1-t)**2*((1+2*t)*a[j]+t*u)+t*t*((3-2*t)*b[j]-(1-t)*v)
    return [value(j) for j in range(1, len(a))]


def rings(label, levels, count, point, mat):
    vertices = [point(z, 2*pi*j/count) for z in levels for j in range(count)]
    faces = [(i+j, i+(j+1)%count, i+(j+1)%count+count, i+j+count)
             for i in range(0,len(vertices)-count,count) for j in range(count)]
    faces += [tuple(reversed(range(count))), tuple(range(len(vertices)-count,len(vertices)))]
    return mesh(label, vertices, faces, mat)


def patch(label, rows, cols, point, material):
    verts = [point(j/cols, i/rows) for i in range(rows+1) for j in range(cols+1)]
    faces = [(k, k+1, k+cols+2, k+cols+1) for i in range(rows)
             for j in range(cols) for k in [i*(cols+1)+j]]
    return mesh(label, verts, faces, material)


class Portrait:
    def __init__(self, design):
        self.design = design
        self.m = {name: paint(name, colors) for name, colors in design['palette'].items()}
        self.head = design['skull']
        self.profile = design['profile']

    def depth(self, x, z):
        width, front, back = sample(self.head, z)
        # A broad facial plane narrows naturally into the temples.
        f = sqrt(max(0., 1-(x/width)**2))
        base = (front+back)/2 - (back-front)*.5*f**.78
        bridge, spread = sample(self.profile, z)
        def bump(cx, cz, w, h):
            return exp(-((abs(x)-cx)/w)**2-((z-cz)/h)**2)
        sculpt = (-bridge*exp(-(x/spread)**2) - .055*bump(.113,.849,.072,.063)
                  + .059*bump(.46,1.44,.32,.19) - .038*bump(.47,1.19,.27,.18)
                  - .052*bump(.47,1.68,.36,.12) - .027*bump(0,.57,.33,.10))
        return base + sculpt*min(1., f*4)

    def build(self):
        def vertex(z, a):
            width, front, back = sample(self.head, z)
            x = width*sin(a)
            y = self.depth(x,z) if cos(a)>=0 else (front+back)/2 - (back-front)*.5*cos(a)
            return x,y,z
        # A decimal control level (e.g. 0.7) and its generated grid point
        # must not become two coincident rings when converted to float32.
        levels = sorted({round(p[0], 6) for p in self.head} |
                        {i/40 for i in range(1, 1+int(self.head[-1][0]*40)) if i/40 < self.head[-1][0]})
        rings('Head.surface', levels, 192, vertex, self.m['skin'])
        for sign in (-1,1):
            self.eye(sign)
            self.ear(sign)
        self.mouth()
        return self

    def ink(self, name, points, w, color='ink', lift=.015, radii=None):
        return stroke(name,[(x,self.depth(x,z)-lift,z) for x,z in points],w,self.m[color],radii)

    def eye(self, sign):
        m = self.m
        side = '.L' if sign==1 else '.R'
        inner, outer, z0, tilt, height = self.design['eye']
        def coord(t, v):
            x = inner+(outer-inner)*t
            arch = max(0., sin(t*pi))**.78
            z = z0+t*tilt + (v-.42)*height*arch
            return x,z
        def xyz(x,z,lift=0):
            y = self.depth(x,z)-.018-.067*max(0.,sin(pi*(x-inner)/(outer-inner)))
            return sign*x,y-lift,z
        def eye_surface(t,v):
            return xyz(*coord(t,v))
        patch('Sclera'+side, 10, 48, eye_surface, m['white'])
        # Clip the iris to the curved palpebral aperture. Keep iris and pupil
        # separate from lid linework so no circle floats outside the eye.
        center = inner+.48*(outer-inner)
        for name, radius, color, lift in [('Limbus',.116,'ink',.006),('Iris',.099,'iris',.012),
                                            ('Pupil',.055,'ink',.018)]:
            def iris(u,v):
                x = center+(2*u-1)*radius
                t = (x-inner)/(outer-inner)
                low, high = coord(t,0)[1], coord(t,1)[1]
                dz = sqrt(max(0.,radius**2-(x-center)**2))
                z = z0+.48*tilt+.026
                lo, hi = max(low,z-dz), min(high,z+dz)
                return xyz(x,lo+v*(hi-lo),lift)
            patch(name+side,8,32,iris,m[color])
        x = center-sign*.034
        oval('Catchlight'+side,xyz(x,z0+.48*tilt+.041,.028),(.018,.012,.016),m['glint'],16)
        for v, name, width in [(0,'Lower lid',.011),(1,'Upper lid',.028)]:
            pts = [xyz(*coord(t/12,v),.024) for t in range(13)]
            stroke(name+side,pts,width,m['ink'],[.13,.41,.62,.78,.9,1,1,1,1,.95,.9,.7,.32])
        self.ink('Lid crease'+side,[(sign*x,z+.062) for x,z in
                 [coord(t,1) for t in (.06,.27,.53,.77,.93)]],.012,'shade',.025,[.05,.78,1,.75,.08])
        self.ink('Brow'+side,[(sign*x,z) for x,z in self.design['brow']],.065,
                 'ink',.028,[.29,.91,1,.77,.08])
        self.ink('Nostril'+side,[(sign*x,z) for x,z in [(.045,.82),(.092,.837),(.134,.85),(.16,.838)]],
                 .012,'ink',.014,[.12,.85,.66,.05])

    def ear(self, sign):
        side = '.L' if sign==1 else '.R'
        oval('Ear'+side,(sign*1.014,-.016,1.275),(.191,.199,.333),self.m['skin']).rotation_euler.y=sign*.32
        oval('Concha'+side,(sign*1.097,-.172,1.29),(.089,.042,.189),self.m['shade']).rotation_euler.y=sign*.32
        stroke('Ear fold'+side,[(sign*x,-.229,z) for x,z in [(1.01,1.18),(1.035,1.32),(1.11,1.396)]],
               .026,self.m['skin'],[.31,1,.12])

    def mouth(self):
        pts=[(-.327,.554),(-.21,.555),(-.06,.568),(0,.561),(.06,.568),(.21,.555),(.327,.554)]
        self.ink('Upper lip',[(x,z+.019) for x,z in pts],.027,'lip',.023,[.01,.6,1,.76,1,.6,.01])
        self.ink('Lower lip',[(-.24,.53),(0,.487),(.24,.53)],.038,'lip',.019,[.03,1,.03])
        self.ink('Lip seam',pts,.014,'ink',.051,[.55,1,.9,.8,.9,1,.55])
        self.ink('Lip light',[(-.135,.498),(-.042,.489),(.036,.495)],.009,'light',.06,[.04,1,.05])
        self.ink('Chin plane',[(-.147,.37),(0,.352),(.147,.37)],.018,'shade',.016,[.05,1,.05])
